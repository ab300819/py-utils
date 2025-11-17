#!/usr/bin/env python3
"""
Find duplicate files by comparing MD5 hashes from CSV files.
"""
import argparse
import csv
import glob
import os
import sys
from collections import defaultdict
from datetime import datetime


def read_csv_file(csv_path):
    """
    Read MD5 and file path data from CSV file.

    Args:
        csv_path: Path to CSV file

    Returns:
        List of tuples (md5_hash, file_path)
    """
    results = []
    try:
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader, None)  # Skip header row

            for row in reader:
                if len(row) >= 2:
                    md5_hash, file_path = row[0], row[1]
                    results.append((md5_hash, file_path))

        print(f"Read {len(results)} entries from {csv_path}")
        return results
    except (IOError, OSError) as e:
        print(f"Error reading CSV file {csv_path}: {e}", file=sys.stderr)
        return []
    except Exception as e:
        print(f"Error parsing CSV file {csv_path}: {e}", file=sys.stderr)
        return []


def find_duplicates(csv_files):
    """
    Find duplicate files across multiple CSV files based on MD5 hash.

    Args:
        csv_files: List of CSV file paths

    Returns:
        Dictionary with MD5 as key and list of file paths as value
    """
    md5_dict = defaultdict(list)

    for csv_file in csv_files:
        entries = read_csv_file(csv_file)
        for md5_hash, file_path in entries:
            md5_dict[md5_hash].append(file_path)

    # Filter only duplicates (MD5 with more than one file)
    duplicates = {md5: paths for md5, paths in md5_dict.items()
                  if len(paths) > 1}

    return duplicates


def write_duplicates_csv(output_path, duplicates):
    """
    Write duplicate files to CSV, grouped by MD5.

    Args:
        output_path: Path to output CSV file
        duplicates: Dictionary with MD5 as key and list of file paths as value
    """
    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['MD5', 'FilePath', 'Group'])

            group_number = 1
            for md5_hash in sorted(duplicates.keys()):
                file_paths = duplicates[md5_hash]
                for file_path in sorted(file_paths):
                    writer.writerow([md5_hash, file_path, group_number])
                group_number += 1

        print(f"\nDuplicates CSV created: {output_path}")
        print(f"Total duplicate groups: {len(duplicates)}")
        total_duplicate_files = sum(len(paths) for paths in
                                    duplicates.values())
        print(f"Total duplicate files: {total_duplicate_files}")
    except (IOError, OSError) as e:
        print(f"Error writing CSV file {output_path}: {e}", file=sys.stderr)
        sys.exit(1)


def get_csv_files_in_directory():
    """
    Get all CSV files in the current directory.

    Returns:
        List of CSV file paths
    """
    csv_files = glob.glob('*.csv')
    return [f for f in csv_files if os.path.isfile(f)]


def main():
    """Main function to process CSV files and find duplicates."""
    parser = argparse.ArgumentParser(
        description='Find duplicate files by comparing MD5 hashes from '
                    'CSV files.'
    )
    parser.add_argument(
        'csv_files',
        nargs='*',
        help='One or more CSV files to process (default: all CSV files in '
             'current directory)'
    )

    args = parser.parse_args()

    # Determine which CSV files to process
    if args.csv_files:
        csv_files = args.csv_files
    else:
        csv_files = get_csv_files_in_directory()
        if not csv_files:
            print("No CSV files found in current directory", file=sys.stderr)
            sys.exit(1)
        print(f"Found {len(csv_files)} CSV file(s) in current directory")

    # Validate CSV files exist
    valid_csv_files = []
    for csv_file in csv_files:
        if os.path.isfile(csv_file):
            valid_csv_files.append(csv_file)
        else:
            print(f"Warning: {csv_file} is not a valid file",
                  file=sys.stderr)

    if not valid_csv_files:
        print("No valid CSV files to process", file=sys.stderr)
        sys.exit(1)

    # Find duplicates
    print(f"\nProcessing {len(valid_csv_files)} CSV file(s)...")
    duplicates = find_duplicates(valid_csv_files)

    if not duplicates:
        print("\nNo duplicate files found")
        return

    # Generate output filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_filename = f"duplicates_{timestamp}.csv"

    # Write results
    write_duplicates_csv(output_filename, duplicates)


if __name__ == '__main__':
    main()
