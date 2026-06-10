import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import tableauserverclient as TSC
import urllib3

# Disable insecure request warnings if the user disables SSL verification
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
    
    # Retrieve target project name/path from specific setting, falling back to general setting
    project_name = os.getenv('TABLEAU_HYPER_PROJECT_NAME', '').strip()
    if not project_name:
        project_name = os.getenv('TABLEAU_PROJECT_NAME', 'Default').strip()
        
    # Retrieve target project ID from specific hyper ID setting, falling back to general ID
    project_id = os.getenv('TABLEAU_HYPER_PROJECT_ID', '').strip()
    if not project_id:
        project_id = os.getenv('TABLEAU_PROJECT_ID', '').strip()
        
    hyper_file_path = os.getenv('TABLEAU_HYPER_FILE_PATH')
    datasource_name = os.getenv('TABLEAU_DATASOURCE_NAME')
    
    # SSL verification setting (default to True)
    verify_ssl_str = os.getenv('TABLEAU_VERIFY_SSL', 'True').strip().lower()
    verify_ssl = verify_ssl_str in ('true', '1', 'yes')

    # Authentication credentials
    token_name = os.getenv('TABLEAU_TOKEN_NAME')
    token_value = os.getenv('TABLEAU_TOKEN_VALUE')
    username = os.getenv('TABLEAU_USERNAME')
    password = os.getenv('TABLEAU_PASSWORD')

    # Validate mandatory inputs
    if not server_url:
        print("[-] Error: TABLEAU_SERVER_URL is not set in the .env file.")
        sys.exit(1)
    if not hyper_file_path:
        print("[-] Error: TABLEAU_HYPER_FILE_PATH is not set in the .env file.")
        sys.exit(1)
    if not datasource_name:
        print("[-] Error: TABLEAU_DATASOURCE_NAME is not set in the .env file.")
        sys.exit(1)

    # 2. Check local Hyper file existence
    hyper_path = Path(hyper_file_path)
    if not hyper_path.exists():
        print(f"[-] Error: Local Hyper file not found at: {hyper_path.resolve()}")
        sys.exit(1)

    print(f"[*] Found Hyper file: {hyper_path.name} ({hyper_path.stat().st_size / (1024*1024):.2f} MB)")

    # 3. Determine Authentication Method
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

    # 4. Connect to Tableau Server and Publish File
    server = TSC.Server(server_url, use_server_version=True)
    
    if not verify_ssl:
        print("[!] Warning: SSL certificate verification is disabled.")
        server.add_http_options({'verify': False})

    try:
        print(f"[*] Connecting to Tableau Server at: {server_url}...")
        with server.auth.sign_in(auth):
            print("[+] Successfully signed in!")
            
            # Fetch projects and construct path hierarchy helper
            all_projects = list(TSC.Pager(server.projects))
            project_lookup = {p.id: p for p in all_projects}

            def get_project_path(p_id):
                path_parts = []
                curr_id = p_id
                while curr_id:
                    p = project_lookup.get(curr_id)
                    if p:
                        path_parts.insert(0, p.name)
                        curr_id = p.parent_id
                    else:
                        break
                return ' / '.join(path_parts) if path_parts else 'Unknown'

            # Find the target project ID
            if project_id:
                target_project_id = project_id
                target_project_name = f"ID: {project_id}"
                p_item = project_lookup.get(project_id)
                if p_item:
                    target_project_name = get_project_path(project_id)
                print(f"[+] Using target project LUID: '{target_project_id}' ({target_project_name})")
            else:
                print(f"[*] Searching for project name or path: '{project_name}'...")
                project = None
                for p in all_projects:
                    full_path = get_project_path(p.id)
                    if full_path.strip().lower() == project_name.strip().lower() or p.name.strip().lower() == project_name.strip().lower():
                        project = p
                        break
                
                if not project:
                    project_paths = [f"'{get_project_path(p.id)}'" for p in all_projects]
                    print(f"[-] Error: Project '{project_name}' not found on the server.")
                    print(f"[*] Available project paths on site '{site_id or 'Default'}': {', '.join(project_paths)}")
                    sys.exit(1)
                    
                print(f"[+] Project '{project_name}' found (LUID: {project.id}).")
                target_project_id = project.id
                target_project_name = get_project_path(project.id)
            
            # Define the datasource metadata item
            new_datasource = TSC.DatasourceItem(project_id=target_project_id, name=datasource_name)
            
            # Publish file
            print(f"[*] Publishing '{hyper_path.name}' to project '{target_project_name}' as '{datasource_name}'...")
            print("[*] Uploading in progress (large files may take some time)...")
            
            published_datasource = server.datasources.publish(
                new_datasource,
                str(hyper_path.resolve()),
                TSC.Server.PublishMode.Overwrite
            )
            
            print(f"[+] Success! Datasource published successfully.")
            print(f"    - Name: {published_datasource.name}")
            print(f"    - ID:   {published_datasource.id}")
            print(f"    - Project: {target_project_name}")
            
            # Construct a helper URL to easily view the published datasource
            site_part = f"/site/{site_id}" if site_id else ""
            print(f"    - Link: {server_url.rstrip('/')}{site_part}/#/datasources/{published_datasource.id}")

    except TSC.ServerResponseError as e:
        print(f"[-] Tableau Server Error occurred: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"[-] An unexpected error occurred: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
