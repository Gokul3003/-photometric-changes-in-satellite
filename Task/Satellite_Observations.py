import pandas as pd
import numpy as np
import json
import os
import matplotlib.pyplot as plt
from scipy.stats import zscore
from datetime import datetime

class SatelliteChangeDetector:
    def __init__(self, data_folder_path):
        self.data_path = data_folder_path
        self.glint_threshold = 5.0  # Degrees around zero SEPA to exclude

    def _load_and_clean_df(self, file_path):
        """Loads CSV and handles header inconsistencies (spaces, case, separators)."""
        if not os.path.exists(file_path):
            # print(f"DEBUG file path -----> {file_path}")
            return None
        
        # Try comma first, then tab if only one column is found
        df = pd.read_csv(file_path)
        # print(f"DEBUG df.columns ------> {df.columns}")
        if len(df.columns) <= 1:
            df = pd.read_csv(file_path, sep='\t')
            
        # Clean column names: strip spaces and standardize case
        df.columns = [c.strip() for c in df.columns]
        
        # Map common variants to standard names
        column_map = {
            'norad_id': 'Norad_id',
            'timestamp': 'Timestamp',
            'equatorial_phase': 'Equatorial_phase',
            'magnitude': 'Magnitude',
            'magnitude_unc': 'Magnitude_unc',
            'sensor': 'Sensor',
            'zeroptd': 'Zeroptd'
        }
        
        # Rename case-insensitively
        new_cols = {}
        for col in df.columns:
            for key, standard in column_map.items():
                if col.lower() == key:
                    new_cols[col] = standard
        # print(f"DEBUG Bew cols ----> {new_cols}")
        df = df.rename(columns=new_cols)
        # print(f"Debug New coloum name {df.columns}")
        return df

    def handle_outliers(self, df):
        """Removes noise using Z-score on Magnitude."""
        if df.empty or 'Magnitude' not in df.columns:
            return df
        # Filter out extreme photometric noise (3-sigma)
        df = df.copy()
        df['z_score'] = zscore(df['Magnitude'].fillna(df['Magnitude'].mean()))
        return df[df['z_score'].abs() <= 3].drop(columns=['z_score'])

    def adjust_for_glinting(self, df):
        """Identifies and removes 'glinting' effects near 0 Phase Angle."""
        if 'Equatorial_phase' not in df.columns:
            return df
        # Glinting confounds detection by creating false brightness spikes.
        # We exclude the specular reflection zone.
        return df[df['Equatorial_phase'].abs() > self.glint_threshold]

    def calculate_deviation(self, current_vals, ref_mean, ref_std):
        """Assigns a degree of deviation (Z-Score)."""
        if ref_std == 0 or np.isnan(ref_std): 
            return 0.0
        # Degree of deviation based on how many standard deviations the current mean is from reference
        return abs((current_vals.mean() - ref_mean) / ref_std)

    def run(self, input_json_path, output_json_path):
        with open(input_json_path, 'r') as f:
            metadata = json.load(f)

        results = []

        for entry in metadata:
            norad_id = entry['norad_id']
            era = entry['era']
            file_path = os.path.join(self.data_path, era, f"{norad_id}.csv")
            
            df = self._load_and_clean_df(file_path)
            if df is None or 'Magnitude' not in df.columns:
                continue

            # Pre-processing
            df = self.handle_outliers(df)
            df['Timestamp'] = pd.to_datetime(df['Timestamp'])
            
            # Define "Normal Element Set" vs "Current Window"
            start_win = pd.to_datetime(entry['current_window']['start']).tz_localize('UTC')
            reference_df = df[df['Timestamp'] < start_win]
            current_df = df[df['Timestamp'] >= start_win]

            # Mitigate Glinting for both sets
            ref_clean = self.adjust_for_glinting(reference_df)
            curr_clean = self.adjust_for_glinting(current_df)

            if not curr_clean.empty and not ref_clean.empty:
                ref_mean = ref_clean['Magnitude'].mean()
                ref_std = ref_clean['Magnitude'].std()
                
                dev_score = self.calculate_deviation(curr_clean['Magnitude'], ref_mean, ref_std)

                # Threshold for a "significant" change
                if dev_score > 1.0: 
                    results.append({
                        "era": era,
                        "norad_id": norad_id,
                        "equatorial_phase": [curr_clean['Equatorial_phase'].min(), curr_clean['Equatorial_phase'].max()],
                        "timestamp": [curr_clean['Timestamp'].min().isoformat(), curr_clean['Timestamp'].max().isoformat()],
                        "deviation_score": round(dev_score, 4)
                    })
                    self.plot_analysis(ref_clean, curr_clean, norad_id)

        with open(output_json_path, 'w') as f:
            json.dump(results, f, indent=4)

    def plot_analysis(self, ref, curr, norad_id):
        plt.figure(figsize=(10, 5))
        plt.scatter(ref['Equatorial_phase'], ref['Magnitude'], c='green', s=2, label='Reference', alpha=0.4)
        plt.scatter(curr['Equatorial_phase'], curr['Magnitude'], c='orange', s=8, label='Current (Detected)')
        plt.gca().invert_yaxis()
        plt.title(f"NORAD {norad_id} Analysis: Phase vs Magnitude")
        plt.xlabel("SEPA [deg]")
        plt.ylabel("Vis Mag")
        plt.legend()
        plt.grid(True, linestyle='--', alpha=0.5)
        plt.savefig(f"analysis_{norad_id}.png")
        plt.close()

# Usage:
detector = SatelliteChangeDetector(r"D:\Downloads\assignment_data\data")
detector.run(r"D:\Downloads\assignment_data\Task\current_data_only.json", r"D:\Downloads\assignment_data\Task\detected_changes.json")