import os
import sys
import csv
from pathlib import Path
from dotenv import load_dotenv
import tableauserverclient as TSC
import urllib3

# Disable insecure request warnings if the user turns off SSL verification
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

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
    
    server_url = os.getenv('TABLEAU_SERVER_URL')
    site_id = os.getenv('TABLEAU_SITE_ID', '')
    
    # SSL verification setting (default to True)
    verify_ssl_str = os.getenv('TABLEAU_VERIFY_SSL', 'True').strip().lower()
    verify_ssl = verify_ssl_str in ('true', '1', 'yes')

    # Authentication credentials
    token_name = os.getenv('TABLEAU_TOKEN_NAME')
    token_value = os.getenv('TABLEAU_TOKEN_VALUE')
    username = os.getenv('TABLEAU_USERNAME')
    password = os.getenv('TABLEAU_PASSWORD')

    # Validate server URL
    if not server_url:
        print("[-] Error: TABLEAU_SERVER_URL is not set in the .env file.")
        sys.exit(1)

    # 2. Determine Authentication Method
    if token_name and token_value:
        print(f"[*] Authenticating using Personal Access Token (PAT): '{token_name}'...")
        auth = TSC.PersonalAccessTokenAuth(
            token_name=token_name,
            personal_access_token=token_value,
            site_id=site_id
        )
    elif username and password:
        print(f"[*] Authenticating using Username/Password for user: '{username}'...")
        auth = TSC.TableauAuth(
            username=username,
            password=password,
            site_id=site_id
        )
    else:
        print("[-] Error: You must specify either a Personal Access Token (TABLEAU_TOKEN_NAME/TABLEAU_TOKEN_VALUE) "
              "or Username/Password (TABLEAU_USERNAME/TABLEAU_PASSWORD) in your .env file.")
        sys.exit(1)

    # 3. Connect to Tableau Server and Query Details
    server = TSC.Server(server_url, use_server_version=True)
    
    if not verify_ssl:
        print("[!] Warning: SSL certificate verification is disabled.")
        server.add_http_options({'verify': False})

    try:
        print(f"[*] Connecting to Tableau Server at: {server_url}...")
        with server.auth.sign_in(auth):
            print("[+] Successfully signed in!")
            
            # Fetch all Projects from server
            print("[*] Fetching all projects (folders) from server...")
            all_projects = list(TSC.Pager(server.projects))
            print(f"[+] Found {len(all_projects)} projects.")

            # Fetch project Vizportal URL ID mappings via Metadata API (GraphQL)
            project_luid_to_vizportal = {}
            project_name_to_vizportal = {}

            # Query workbooks for project mappings
            query_wb = """
            {
              workbooks {
                projectName
                projectLuid
                projectVizportalUrlId
              }
            }
            """
            try:
                print("[*] Querying Metadata API (workbooks) for project ID mapping...")
                wb_res = server.metadata.query(query_wb)
                if wb_res and 'data' in wb_res and wb_res['data']:
                    for wb in wb_res['data'].get('workbooks', []) or []:
                        luid = wb.get('projectLuid')
                        name = wb.get('projectName')
                        viz_id = wb.get('projectVizportalUrlId')
                        if luid and viz_id:
                            project_luid_to_vizportal[luid] = viz_id
                        if name and viz_id:
                            project_name_to_vizportal[name] = viz_id
            except Exception as e:
                print(f"[!] Warning: Could not query workbooks from Metadata API: {e}")

            # Query publishedDatasources for project mappings
            query_ds = """
            {
              publishedDatasources {
                projectName
                projectVizportalUrlId
              }
            }
            """
            try:
                print("[*] Querying Metadata API (datasources) for project ID mapping...")
                ds_res = server.metadata.query(query_ds)
                if ds_res and 'data' in ds_res and ds_res['data']:
                    for ds in ds_res['data'].get('publishedDatasources', []) or []:
                        name = ds.get('projectName')
                        viz_id = ds.get('projectVizportalUrlId')
                        if name and viz_id:
                            project_name_to_vizportal[name] = viz_id
            except Exception as e:
                print(f"[!] Warning: Could not query published datasources from Metadata API: {e}")

            # Fetch Datasources using Pager to handle pagination
            print("[*] Fetching all datasources from server...")
            all_datasources = list(TSC.Pager(server.datasources))
            print(f"[+] Found {len(all_datasources)} datasources.")
            
            # Fetch Workbooks using Pager
            print("[*] Fetching all workbooks from server...")
            all_workbooks = list(TSC.Pager(server.workbooks))
            print(f"[+] Found {len(all_workbooks)} workbooks.")

            # Ensure output directory exists at the project root
            output_dir = Path(__file__).parent.parent / 'output'
            output_dir.mkdir(exist_ok=True)

            # Build project LUID -> project object lookup and helper function to construct paths
            project_lookup = {p.id: p for p in all_projects}

            def get_project_path(project_id):
                path_parts = []
                curr_id = project_id
                while curr_id:
                    p = project_lookup.get(curr_id)
                    if p:
                        path_parts.insert(0, p.name)
                        curr_id = p.parent_id
                    else:
                        break
                return ' / '.join(path_parts) if path_parts else 'Unknown'

            # 4. Export Projects list
            proj_file = output_dir / 'tableau_projects.csv'
            print(f"\n[*] Exporting projects (folders) to '{proj_file}'...")
            with open(proj_file, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Project Path', 'Project Name', 'LUID (Project ID)', 'Parent LUID', 'Vizportal ID (URL ID)', 'Browser URL'])
                
                print("\n" + "="*145)
                print(f"{'PROJECT PATH':<40} | {'LUID (PROJECT ID)':<36} | {'VIZPORTAL ID':<15} | {'BROWSER URL':<45}")
                print("="*145)
                
                for p in all_projects:
                    proj_path = get_project_path(p.id)
                    
                    # Try to resolve Vizportal ID
                    vizportal_id = project_luid_to_vizportal.get(p.id)
                    if not vizportal_id:
                        vizportal_id = project_name_to_vizportal.get(p.name)
                    
                    vizportal_str = vizportal_id if vizportal_id else "Not Found"
                    
                    # Construct click-friendly browser URL
                    site_part = f"/site/{site_id}" if site_id else ""
                    id_for_url = vizportal_id if vizportal_id else p.id
                    browser_url = f"{server_url.rstrip('/')}/#{site_part}/projects/{id_for_url}"
                    
                    writer.writerow([proj_path, p.name, p.id, p.parent_id, vizportal_str, browser_url])
                    
                    # Print formatted terminal preview
                    proj_path_trunc = proj_path[:40] if len(proj_path) > 40 else proj_path
                    print(f"{proj_path_trunc:<40} | {p.id:<36} | {vizportal_str:<15} | {browser_url}")

            # 5. Export Datasources list
            ds_file = output_dir / 'tableau_datasources.csv'
            print(f"\n[*] Exporting datasources to '{ds_file}'...")
            with open(ds_file, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Datasource Name', 'LUID (ID)', 'Project Path', 'Project LUID', 'Project Vizportal ID', 'Type'])
                
                print("\n" + "="*145)
                print(f"{'DATASOURCE NAME':<35} | {'LUID (ID)':<36} | {'PROJECT PATH':<35} | {'PROJECT VIZPORTAL ID':<20}")
                print("="*145)
                
                for ds in all_datasources:
                    project_id = getattr(ds, 'project_id', 'Unknown')
                    project_path = get_project_path(project_id)
                    ds_type = getattr(ds, 'datasource_type', 'Unknown')
                    
                    project_vizportal_id = project_luid_to_vizportal.get(project_id)
                    if not project_vizportal_id and project_path != 'Unknown':
                        proj_name = project_path.split(' / ')[-1]
                        project_vizportal_id = project_name_to_vizportal.get(proj_name)
                    
                    project_vizportal_str = project_vizportal_id if project_vizportal_id else "Not Found"
                    
                    writer.writerow([ds.name, ds.id, project_path, project_id, project_vizportal_str, ds_type])
                    
                    # Print formatted terminal preview
                    ds_name_trunc = ds.name[:35] if len(ds.name) > 35 else ds.name
                    proj_path_trunc = project_path[:35] if len(project_path) > 35 else project_path
                    print(f"{ds_name_trunc:<35} | {ds.id:<36} | {proj_path_trunc:<35} | {project_vizportal_str:<20}")
                
            # 6. Export Workbooks list
            wb_file = output_dir / 'tableau_workbooks.csv'
            print(f"\n[*] Exporting workbooks to '{wb_file}'...")
            with open(wb_file, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Workbook Name', 'LUID (ID)', 'Project Path', 'Project LUID', 'Project Vizportal ID', 'Size (MB)'])
                
                print("\n" + "="*145)
                print(f"{'WORKBOOK NAME':<35} | {'LUID (ID)':<36} | {'PROJECT PATH':<35} | {'PROJECT VIZPORTAL ID':<20}")
                print("="*145)
                
                for wb in all_workbooks:
                    project_id = getattr(wb, 'project_id', 'Unknown')
                    project_path = get_project_path(project_id)
                    size_mb = getattr(wb, 'size', 'Unknown')
                    
                    project_vizportal_id = project_luid_to_vizportal.get(project_id)
                    if not project_vizportal_id and project_path != 'Unknown':
                        proj_name = project_path.split(' / ')[-1]
                        project_vizportal_id = project_name_to_vizportal.get(proj_name)
                    
                    project_vizportal_str = project_vizportal_id if project_vizportal_id else "Not Found"
                    
                    writer.writerow([wb.name, wb.id, project_path, project_id, project_vizportal_str, size_mb])
                    
                    # Print formatted terminal preview
                    wb_name_trunc = wb.name[:35] if len(wb.name) > 35 else wb.name
                    proj_path_trunc = project_path[:35] if len(project_path) > 35 else project_path
                    print(f"{wb_name_trunc:<35} | {wb.id:<36} | {proj_path_trunc:<35} | {project_vizportal_str:<20}")

            print("\n[+] Export process finished successfully:")
            print(f"    - Projects saved to:    {Path(proj_file).resolve()}")
            print(f"    - Datasources saved to: {Path(ds_file).resolve()}")
            print(f"    - Workbooks saved to:   {Path(wb_file).resolve()}")

    except TSC.ServerResponseError as e:
        print(f"[-] Tableau Server Error occurred: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"[-] An unexpected error occurred: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
