import os 
from git import Repo

CLONE_DIR = "cloned_repos"

def clone_repo(url: str) -> str:
    """clone a github repo into cloned_repo/ and return its local path"""
    os.makedirs(CLONE_DIR, exist_ok=True)

    repo_name = url.rstrip("/").split("/")[-1].replace(".git","")
    local_path = os.path.join(CLONE_DIR, repo_name)


    if os.path.exists(local_path):
        print(f"already cloned: {local_path}")
        return local_path

    print(f"cloning {url}...")
    Repo.clone_from(url,local_path,depth=1)
    print(f"Done: {local_path}")
    return local_path