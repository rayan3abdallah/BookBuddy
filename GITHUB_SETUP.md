# GitHub Setup Guide for BookBuddy

Follow these steps to upload your BookBuddy project to GitHub:

## Step 1: Configure Git (if not already done)

Open PowerShell in the BookBuddy directory and run:

```powershell
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

Replace "Your Name" and "your.email@example.com" with your actual name and email.

## Step 2: Remove Old Files (if needed)

If you want to exclude the old Streamlit files (`app.py` and `.streamlit/`):

```powershell
git rm app.py
git rm -r .streamlit
```

## Step 3: Create Initial Commit

```powershell
git add .
git commit -m "Initial commit: BookBuddy - AI-powered document Q&A assistant"
```

## Step 4: Create a GitHub Repository

1. Go to [GitHub.com](https://github.com) and sign in
2. Click the **+** icon in the top right corner
3. Select **New repository**
4. Name it `BookBuddy` (or any name you prefer)
5. **DO NOT** initialize with README, .gitignore, or license (we already have these)
6. Click **Create repository**

## Step 5: Push to GitHub

After creating the repository, GitHub will show you commands. Use these:

```powershell
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/BookBuddy.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your GitHub username.

If you're using SSH instead of HTTPS:

```powershell
git remote add origin git@github.com:YOUR_USERNAME/BookBuddy.git
git push -u origin main
```

## Step 6: Verify

Visit your GitHub repository page to see all your files uploaded!

## Notes

- The `.gitignore` file is already configured to exclude:
  - Python cache files (`__pycache__/`)
  - Virtual environments (`venv/`, `env/`)
  - Storage files (`.bookbuddy_storage/`, `vector_db/`, `uploads/`)
  - IDE files (`.vscode/`, `.idea/`)
  - OS files (`.DS_Store`, `Thumbs.db`)

- Your uploaded documents and storage will **NOT** be uploaded (as intended for privacy)

- Make sure your `config.json` doesn't contain any sensitive API keys or passwords

## Future Updates

To push future changes:

```powershell
git add .
git commit -m "Description of changes"
git push
```

