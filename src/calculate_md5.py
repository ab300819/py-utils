#!/usr/bin/env python3
"""
Calculate MD5 hash for all files in specified directories and output to CSV.
"""
import argparse
import csv
import hashlib
import os
import sys


def calculate_file_md5(file_path, block_size=65536):
    """
    Calculate MD5 hash of a file.

    Args:
        file_path: Path to the file
        block_size: Size of blocks to read at a time

    Returns:
        MD5 hash as hexadecimal string
    """
    md5_hash = hashlib.md5()
    try:
        with open(file_path, 'rb') as f:
            while True:
                data = f.read(block_size)
                if not data:
                    break
                md5_hash.update(data)
        return md5_hash.hexdigest()
    except (IOError, OSError) as e:
        print(f"Error reading file {file_path}: {e}", file=sys.stderr)
        return None


def process_directory(directory_path):
    """
    Process all files in a directory and calculate their MD5 hashes.

    Args:
        directory_path: Path to the directory to process

    Returns:
        List of tuples (md5_hash, absolute_file_path)
    """
    results = []
    directory_path = os.path.abspath(directory_path)

    if not os.path.isdir(directory_path):
        print(f"Warning: {directory_path} is not a directory",
              file=sys.stderr)
        return results

    print(f"Processing directory: {directory_path}")

    for root, dirs, files in os.walk(directory_path):
        for filename in files:
            file_path = os.path.join(root, filename)
            absolute_path = os.path.abspath(file_path)

            md5_hash = calculate_file_md5(file_path)
            if md5_hash is not None:
                results.append((md5_hash, absolute_path))

    return results


def write_csv(output_path, data):
    """
    Write MD5 and file path data to CSV file.

    Args:
        output_path: Path to output CSV file
        data: List of tuples (md5_hash, file_path)
    """
    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['MD5', 'FilePath'])
            writer.writerows(data)
        print(f"CSV file created: {output_path}")
        print(f"Total files processed: {len(data)}")
    except (IOError, OSError) as e:
        print(f"Error writing CSV file {output_path}: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    """Main function to process command line arguments and generate CSV."""
    parser = argparse.ArgumentParser(
        description='Calculate MD5 hash for all files in directories and '
                    'output to CSV files.'
    )
    parser.add_argument(
        'directories',
        nargs='*',
        default=['.'],
        help='One or more directory paths to process (default: current '
             'directory)'
    )

    args = parser.parse_args()

    for directory in args.directories:
        # Process directory
        results = process_directory(directory)

        if not results:
            print(f"No files found in {directory}", file=sys.stderr)
            continue

        # Generate output CSV filename based on directory name
        dir_name = os.path.basename(os.path.abspath(directory))
        if not dir_name or dir_name == '.':
            dir_name = 'current'
        output_filename = f"md5_{dir_name}.csv"

        # Write results to CSV
        write_csv(output_filename, results)


if __name__ == '__main__':
    main()
