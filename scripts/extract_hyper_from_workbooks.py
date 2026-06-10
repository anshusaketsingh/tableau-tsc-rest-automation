import os
import sys
import zipfile
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from dotenv import load_dotenv

def sanitize_filename(name):
    # Remove characters unsafe for file systems: / \ : * ? " < > |
    sanitized = re.sub(r'[\\/*?:"<>|]', '', name)
    # Replace underscores and hyphens with spaces
    sanitized = sanitized.replace('_', ' ').replace('-', ' ')
    # Replace multiple spaces with a single space
    return re.sub(r'\s+', ' ', sanitized).strip()

def split_camel_case(text):
    # Insert space before capital letters to split CamelCase names (e.g. BrewingTheCoffee -> Brewing The Coffee)
    # Only split if preceded by a letter or number, and followed by a lowercase letter
    return re.sub(r'(?<=[a-zA-Z0-9])(?=[A-Z][a-z])', ' ', text)

def format_title(text):
    minor_words = {'in', 'the', 'of', 'and', 'for', 'a', 'an', 'to', 'with', 'at', 'by'}
    acronyms = {'ESG', 'UK', 'USA', 'EU', 'ADP', 'WIP', 'LUID', 'ID'}
    
    words = text.split(' ')
    formatted = []
    for i, w in enumerate(words):
        # Handle parenthesized words like (Assignment)
        inner_w = w.strip('()')
        is_parenthesized = w.startswith('(') and w.endswith(')')
        
        # Format based on acronyms or grammar rules
        if inner_w.upper() in acronyms:
            w_formatted = inner_w.upper()
        elif inner_w.lower() in minor_words and i > 0:
            w_formatted = inner_w.lower()
        else:
            w_formatted = inner_w.capitalize()
            
        if is_parenthesized:
            w_formatted = f"({w_formatted})"
        formatted.append(w_formatted)
        
    if formatted:
        # Ensure the very first character of the title is capitalized
        first = formatted[0]
        if first.startswith('(') and len(first) > 1:
            formatted[0] = f"({first[1].upper()}{first[2:]}"
        else:
            formatted[0] = first.capitalize()
            
    return ' '.join(formatted)

def to_formal_workbook_name(workbook_name):
    wb_clean = split_camel_case(sanitize_filename(workbook_name))
    return re.sub(r'\s+', ' ', format_title(wb_clean)).strip()

def to_formal_name(workbook_name, datasource_caption):
    """
    Converts workbook names and datasource captions into a formal Title Case standard,
    preserving major acronyms and lowercase grammar words.
    Formats as: "Workbook Name - Datasource Name.hyper"
    """
    wb_formal = to_formal_workbook_name(workbook_name)
    
    ds_clean = split_camel_case(sanitize_filename(datasource_caption))
    ds_formal = re.sub(r'\s+', ' ', format_title(ds_clean)).strip()
    
    # Return standard formal naming representation
    return f"{wb_formal} - {ds_formal}.hyper"

def get_hyper_to_caption_mapping(twbx_path):
    """
    Parses the internal .twb XML file from a packaged workbook (.twbx)
    to map raw extract filenames (e.g. TEMP_xxxx.hyper) to user-friendly captions.
    """
    mapping = {}
    try:
        with zipfile.ZipFile(twbx_path, 'r') as zip_ref:
            twb_files = [f for f in zip_ref.namelist() if f.endswith('.twb')]
            if not twb_files:
                return mapping
            
            twb_content = zip_ref.read(twb_files[0])
            root = ET.fromstring(twb_content)
            
            for ds in root.findall('.//datasource'):
                caption = ds.get('caption')
                if not caption:
                    continue
                
                for conn in ds.findall('.//connection'):
                    dbname = conn.get('dbname')
                    if dbname and dbname.endswith('.hyper'):
                        filename = Path(dbname).name
                        mapping[filename] = caption
    except Exception as e:
        print(f"    [!] Warning: Failed to parse XML structure for captions: {e}")
    return mapping

def main():
    # 1. Find and load configuration from .env file
    env_locations = [
        Path('.env'),
        Path(__file__).parent / '.env',
        Path(__file__).parent.parent / '.env'
    ]
    env_path = None
    for loc in env_locations:
        if loc.exists():
            env_path = loc
            break
            
    if not env_path:
        print("[-] Error: '.env' file not found.")
        print("Please configure your credentials in a '.env' file at the project root.")
        sys.exit(1)
        
    load_dotenv(dotenv_path=env_path)
    
    workbooks_dir_str = os.getenv('TABLEAU_WORKBOOKS_DIR', 'workbooks')
    datasource_dir_str = os.getenv('TABLEAU_DATASOURCE_DIR', 'datasources')

    # 2. Determine paths and ensure they exist relative to the project root
    project_root = Path(__file__).parent.parent
    
    workbooks_dir = Path(workbooks_dir_str)
    if not workbooks_dir.is_absolute():
        workbooks_dir = project_root / workbooks_dir
        
    datasource_dir = Path(datasource_dir_str)
    if not datasource_dir.is_absolute():
        datasource_dir = project_root / datasource_dir

    # Verify input directory exists
    if not workbooks_dir.exists():
        print(f"[-] Error: Local workbooks directory not found at: {workbooks_dir.resolve()}")
        print(f"Please ensure the directory exists and contains '.twbx' files.")
        sys.exit(1)
        
    datasource_dir.mkdir(parents=True, exist_ok=True)

    print(f"[*] Scanning local workbooks directory: {workbooks_dir.resolve()}")
    print(f"[*] Output directory for extracted extracts: {datasource_dir.resolve()}")

    # 3. Find all packaged workbook (.twbx) files in the directory
    twbx_files = list(workbooks_dir.glob('**/*.twbx'))
    print(f"[+] Found {len(twbx_files)} packaged workbooks (.twbx) to scan.")

    hyper_extracted_count = 0

    for twbx_path in twbx_files:
        workbook_name = twbx_path.stem
        print(f"\n[*] Processing local workbook file: '{twbx_path.name}'...")

        # Parse XML to get friendly datasource caption mapping
        caption_mapping = get_hyper_to_caption_mapping(twbx_path)

        # Unzip and extract .hyper files
        try:
            with zipfile.ZipFile(twbx_path, 'r') as zip_ref:
                hyper_files = [f for f in zip_ref.namelist() if f.endswith('.hyper')]
                
                if not hyper_files:
                    print(f"    - No .hyper files found in this packaged workbook.")
                    continue
                    
                print(f"    - Found {len(hyper_files)} Hyper extract(s) in zip.")
                
                # Check mapping for logs
                if caption_mapping:
                    print(f"    - Found {len(caption_mapping)} data source caption mapping(s).")
                    for filename, caption in caption_mapping.items():
                        print(f"      * '{filename}' -> '{caption}'")

                for hyper_file_in_zip in hyper_files:
                    original_hyper_name = Path(hyper_file_in_zip).name
                    
                    # Determine target filename using the formal naming formatter
                    if len(hyper_files) == 1:
                        # Single extract workbook: name it after the workbook
                        unique_hyper_name = f"{to_formal_workbook_name(workbook_name)}.hyper"
                    else:
                        # Multi-extract workbook: name it Workbook - Datasource
                        if original_hyper_name in caption_mapping:
                            caption = caption_mapping[original_hyper_name]
                            unique_hyper_name = to_formal_name(workbook_name, caption)
                        else:
                            unique_hyper_name = to_formal_name(workbook_name, original_hyper_name)
                    
                    target_path = datasource_dir / unique_hyper_name
                    
                    print(f"    - Extracting '{hyper_file_in_zip}' to '{target_path.relative_to(project_root)}'...")
                    
                    # Extract file contents
                    with zip_ref.open(hyper_file_in_zip) as source_file, \
                         open(target_path, 'wb') as dest_file:
                        dest_file.write(source_file.read())
                        
                    hyper_extracted_count += 1
                    print(f"      [+] Extracted successfully as: '{unique_hyper_name}'")
                    
        except Exception as e:
            print(f"    [-] Error processing workbook '{twbx_path.name}': {e}")
            
    print(f"\n[+] Local extraction process finished successfully.")
    print(f"    - Total local workbooks scanned: {len(twbx_files)}")
    print(f"    - Total Hyper files extracted: {hyper_extracted_count}")
    print(f"    - Extracted datasources folder: {datasource_dir.resolve()}")

if __name__ == '__main__':
    main()
