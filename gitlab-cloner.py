#!/usr/bin/env python3
"""
GitLab Group Repository Cloner
Clones all repositories from a specific GitLab group and its subgroups.
"""

import sys
import gitlab
from pathlib import Path
import subprocess
IMPORT OS

# ============================================================================
# CONFIGURATION
# ============================================================================
GITLAB_URL = os.getenv("GITLAB_URL")
GITLAB_TOKEN = os.getenv("GITLAB_TOKEN")
GROUP_PATH = "mygroup/mysubgroup"  # ONLY clone this group and subgroups
ROOT_CLONE_PATH = "./my_repos/"
CLONE_METHOD = "http"  # Options: "ssh" or "http"

# ============================================================================
# SCRIPT
# ============================================================================

class GitLabGroupCloner:
    def __init__(self, gitlab_url: str, token: str, root_path: str, clone_method: str = "ssh"):
        """Initialize the GitLab Group Cloner."""
        self.gitlab_url = gitlab_url
        self.root_path = Path(root_path)
        self.clone_method = clone_method.lower()

        # Connect to GitLab
        try:
            self.gl = gitlab.Gitlab(gitlab_url, private_token=token)
            self.gl.auth()
            print(f"✓ Successfully authenticated to {gitlab_url}")
            print(f"✓ Logged in as: {self.gl.user.username}")
        except Exception as e:
            print(f"✗ Failed to authenticate: {e}")
            sys.exit(1)

        # Create root directory
        self.root_path.mkdir(parents=True, exist_ok=True)

        self.stats = {
            'total': 0,
            'cloned': 0,
            'updated': 0,
            'failed': 0
        }

    def clone_or_update_repo(self, project) -> bool:
        """Clone a repository or update it if it already exists."""
        # Determine clone URL
        if self.clone_method == "ssh":
            clone_url = project.ssh_url_to_repo
        else:
            clone_url = project.http_url_to_repo

        # Build local path preserving group structure
        local_path = self.root_path / project.path_with_namespace

        try:
            if local_path.exists():
                # Update existing repo
                print(f"  ↻ Updating: {project.path_with_namespace}")
                result = subprocess.run(
                    ["git", "-C", str(local_path), "pull"],
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                if result.returncode == 0:
                    print(f"    ✓ Updated successfully")
                    self.stats['updated'] += 1
                    return True
                else:
                    print(f"    ✗ Failed to update: {result.stderr}")
                    self.stats['failed'] += 1
                    return False
            else:
                # Clone new repo
                print(f"  ⬇ Cloning: {project.path_with_namespace}")
                local_path.parent.mkdir(parents=True, exist_ok=True)

                result = subprocess.run(
                    ["git", "clone", clone_url, str(local_path)],
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                if result.returncode == 0:
                    print(f"    ✓ Cloned successfully")
                    self.stats['cloned'] += 1
                    return True
                else:
                    print(f"    ✗ Failed to clone: {result.stderr}")
                    self.stats['failed'] += 1
                    return False

        except subprocess.TimeoutExpired:
            print(f"    ✗ Timeout while processing repository")
            self.stats['failed'] += 1
            return False
        except Exception as e:
            print(f"    ✗ Error: {e}")
            self.stats['failed'] += 1
            return False

    def clone_group(self, group_path: str, archived: bool = False):
        """
        Clone all projects from a specific group and its subgroups.

        Args:
            group_path: Path to the group (e.g., 'consumer1/dataplatform')
            archived: Include archived projects (default: False)
        """
        print(f"\n{'='*70}")
        print(f"Cloning repositories from group: {group_path}")
        print(f"{'='*70}\n")

        try:
            # Get the specific group
            print(f"Fetching group information for: {group_path}")
            group = self.gl.groups.get(group_path)
            print(f"✓ Found group: {group.name} (ID: {group.id})")
            print(f"  Description: {group.description or 'N/A'}")
            print(f"  Web URL: {group.web_url}\n")

            # Get all projects in this group and subgroups
            print("Fetching all projects in this group and its subgroups...")

            # include_subgroups=True gets projects from all nested subgroups
            projects = group.projects.list(
                include_subgroups=True,
                archived=archived,
                get_all=True
            )

            self.stats['total'] = len(projects)
            print(f"✓ Found {self.stats['total']} repositories\n")

            if self.stats['total'] == 0:
                print("⚠ No repositories found in this group.")
                return

            # Clone each project
            for idx, project in enumerate(projects, 1):
                # Get full project details
                full_project = self.gl.projects.get(project.id)
                print(f"[{idx}/{self.stats['total']}] Processing: {full_project.path_with_namespace}")
                self.clone_or_update_repo(full_project)
                print()

        except gitlab.exceptions.GitlabGetError as e:
            print(f"✗ Group not found: {group_path}")
            print(f"  Error: {e}")
            print(f"\n  Make sure:")
            print(f"  1. The group path is correct")
            print(f"  2. You have access to this group")
            print(f"  3. Your token has the necessary permissions")
            sys.exit(1)
        except Exception as e:
            print(f"✗ Error: {e}")
            sys.exit(1)

    def print_summary(self):
        """Print summary statistics."""
        print(f"\n{'='*70}")
        print(f"SUMMARY")
        print(f"{'='*70}")
        print(f"Total repositories found: {self.stats['total']}")
        print(f"  ✓ Newly cloned:        {self.stats['cloned']}")
        print(f"  ↻ Updated:             {self.stats['updated']}")
        print(f"  ✗ Failed:              {self.stats['failed']}")
        print(f"{'='*70}\n")
        print(f"All repositories are in: {self.root_path.absolute()}")


def main():
    """Main execution function."""
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║         GitLab Group Repository Cloner                    ║
    ║         Clones repos from a specific group                ║
    ╚═══════════════════════════════════════════════════════════╝
    """)

    # Check if git is installed
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("✗ Error: Git is not installed or not in PATH")
        sys.exit(1)

    # Initialize cloner
    cloner = GitLabGroupCloner(
        gitlab_url=GITLAB_URL,
        token=GITLAB_TOKEN,
        root_path=ROOT_CLONE_PATH,
        clone_method=CLONE_METHOD
    )

    # Clone all projects from the specific group
    cloner.clone_group(GROUP_PATH, archived=False)

    # Print summary
    cloner.print_summary()


if __name__ == "__main__":
    main()
