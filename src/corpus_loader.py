"""
Corpus Loader for GitHub Issues

This module handles downloading and processing GitHub issues as the corpus
for the Layer10 memory system. Uses a public GitHub repository as the data source.
"""

import os
import json
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
import time


class GitHubCorpusLoader:
    """Loader for GitHub issues and PRs as corpus"""
    
    # Using Python's own GitHub repo as example corpus
    DEFAULT_REPO = "python/cpython"
    API_BASE = "https://api.github.com"
    
    def __init__(self, repo: str = DEFAULT_REPO, output_dir: str = "data/corpus"):
        self.repo = repo
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.issues_file = self.output_dir / "issues.jsonl"
        self.prs_file = self.output_dir / "pull_requests.jsonl"
        self.comments_file = self.output_dir / "comments.jsonl"
    
    def fetch_issues(self, limit: int = 100, state: str = "all") -> None:
        """Fetch issues from GitHub"""
        print(f"Fetching {limit} issues from {self.repo}...")
        
        url = f"{self.API_BASE}/repos/{self.repo}/issues"
        params = {
            "state": state,
            "per_page": min(100, limit),
            "page": 1,
            "sort": "updated",
            "direction": "desc"
        }
        
        count = 0
        with open(self.issues_file, 'w') as f:
            while count < limit:
                response = self.session.get(url, params=params)
                
                if response.status_code != 200:
                    print(f"Error: {response.status_code}")
                    break
                
                issues = response.json()
                if not issues:
                    break
                
                for issue in issues:
                    # Skip PRs (they appear in issues list)
                    if 'pull_request' not in issue:
                        f.write(json.dumps({
                            'id': issue['number'],
                            'title': issue['title'],
                            'body': issue['body'] or '',
                            'user': issue['user']['login'],
                            'created_at': issue['created_at'],
                            'updated_at': issue['updated_at'],
                            'state': issue['state'],
                            'labels': [l['name'] for l in issue['labels']],
                            'url': issue['html_url'],
                            'comments_count': issue['comments'],
                            'reactions': issue.get('reactions', {})
                        }) + '\n')
                        count += 1
                        
                        if count >= limit:
                            break
                
                params['page'] += 1
                time.sleep(0.5)  # Rate limiting
        
        print(f"Saved {count} issues to {self.issues_file}")
    
    def fetch_pull_requests(self, limit: int = 50) -> None:
        """Fetch pull requests from GitHub"""
        print(f"Fetching {limit} pull requests from {self.repo}...")
        
        url = f"{self.API_BASE}/repos/{self.repo}/pulls"
        params = {
            "state": "all",
            "per_page": min(100, limit),
            "page": 1,
            "sort": "updated",
            "direction": "desc"
        }
        
        count = 0
        with open(self.prs_file, 'w') as f:
            while count < limit:
                response = self.session.get(url, params=params)
                
                if response.status_code != 200:
                    print(f"Error: {response.status_code}")
                    break
                
                prs = response.json()
                if not prs:
                    break
                
                for pr in prs:
                    f.write(json.dumps({
                        'id': pr['number'],
                        'title': pr['title'],
                        'body': pr['body'] or '',
                        'user': pr['user']['login'],
                        'created_at': pr['created_at'],
                        'updated_at': pr['updated_at'],
                        'state': pr['state'],
                        'merged': pr['merged'],
                        'merged_at': pr['merged_at'],
                        'labels': [l['name'] for l in pr['labels']],
                        'url': pr['html_url'],
                        'comments_count': pr['comments'],
                        'review_comments_count': pr.get('review_comments', 0)
                    }) + '\n')
                    count += 1
                    
                    if count >= limit:
                        break
                
                params['page'] += 1
                time.sleep(0.5)
        
        print(f"Saved {count} pull requests to {self.prs_file}")
    
    def fetch_comments(self, issue_numbers: Optional[List[int]] = None, limit: int = 200) -> None:
        """Fetch comments for issues/PRs"""
        print(f"Fetching comments (max {limit})...")
        
        # Load issues to get comment URLs
        if not issue_numbers:
            issue_numbers = []
            if self.issues_file.exists():
                with open(self.issues_file) as f:
                    for i, line in enumerate(f):
                        if i < 10:  # Fetch comments for first 10 issues
                            data = json.loads(line)
                            issue_numbers.append(data['id'])
        
        count = 0
        with open(self.comments_file, 'w') as f:
            for issue_num in issue_numbers:
                url = f"{self.API_BASE}/repos/{self.repo}/issues/{issue_num}/comments"
                params = {"per_page": 100, "page": 1}
                
                while count < limit:
                    response = self.session.get(url, params=params)
                    
                    if response.status_code != 200:
                        break
                    
                    comments = response.json()
                    if not comments:
                        break
                    
                    for comment in comments:
                        f.write(json.dumps({
                            'issue_id': issue_num,
                            'comment_id': comment['id'],
                            'user': comment['user']['login'],
                            'body': comment['body'],
                            'created_at': comment['created_at'],
                            'updated_at': comment['updated_at'],
                            'url': comment['html_url']
                        }) + '\n')
                        count += 1
                        
                        if count >= limit:
                            break
                    
                    params['page'] += 1
                    time.sleep(0.5)
                    
                    if count >= limit:
                        break
        
        print(f"Saved {count} comments to {self.comments_file}")
    
    def load_corpus(self) -> Dict[str, List[Dict[str, Any]]]:
        """Load corpus from saved files"""
        corpus = {
            'issues': [],
            'pull_requests': [],
            'comments': []
        }
        
        if self.issues_file.exists():
            with open(self.issues_file) as f:
                corpus['issues'] = [json.loads(line) for line in f]
        
        if self.prs_file.exists():
            with open(self.prs_file) as f:
                corpus['pull_requests'] = [json.loads(line) for line in f]
        
        if self.comments_file.exists():
            with open(self.comments_file) as f:
                corpus['comments'] = [json.loads(line) for line in f]
        
        return corpus
    
    def download_all(self, issues_limit: int = 100, prs_limit: int = 50, comments_limit: int = 200):
        """Download complete corpus"""
        print(f"Starting corpus download for {self.repo}")
        self.fetch_issues(limit=issues_limit)
        self.fetch_pull_requests(limit=prs_limit)
        self.fetch_comments(limit=comments_limit)
        print("Corpus download complete!")
    
    @staticmethod
    def download_public_example(output_dir: str = "data/corpus"):
        """Download a pre-made smaller corpus for quick testing"""
        # This creates a minimal example corpus
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        issues = [
            {
                "id": 1,
                "title": "Fix authentication bug",
                "body": "Users cannot log in with SSO",
                "user": "alice",
                "created_at": "2024-01-01T10:00:00Z",
                "updated_at": "2024-01-05T15:30:00Z",
                "state": "closed",
                "labels": ["bug", "authentication"],
                "url": "https://github.com/example/repo/issues/1",
                "comments_count": 5,
                "reactions": {"total_count": 3}
            },
            {
                "id": 2,
                "title": "Add dark mode support",
                "body": "Implement dark mode for the UI",
                "user": "bob",
                "created_at": "2024-01-02T11:00:00Z",
                "updated_at": "2024-01-10T09:00:00Z",
                "state": "open",
                "labels": ["feature", "ui"],
                "url": "https://github.com/example/repo/issues/2",
                "comments_count": 12,
                "reactions": {"total_count": 8}
            }
        ]
        
        with open(output_path / "issues.jsonl", 'w') as f:
            for issue in issues:
                f.write(json.dumps(issue) + '\n')
        
        comments = [
            {
                "issue_id": 1,
                "comment_id": 101,
                "user": "charlie",
                "body": "I can confirm this issue on Windows",
                "created_at": "2024-01-02T12:00:00Z",
                "updated_at": "2024-01-02T12:00:00Z",
                "url": "https://github.com/example/repo/issues/1#issuecomment-101"
            }
        ]
        
        with open(output_path / "comments.jsonl", 'w') as f:
            for comment in comments:
                f.write(json.dumps(comment) + '\n')
        
        print(f"Created example corpus in {output_dir}")


if __name__ == "__main__":
    # Create example corpus
    GitHubCorpusLoader.download_public_example()
