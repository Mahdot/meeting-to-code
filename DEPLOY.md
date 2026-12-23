# Put Meeting-to-Code online, step by step

## 1. Get your keys (keep them secret)
| Name | Where | Needed for | Cost |
|---|---|---|---|
| ANTHROPIC_API_KEY | platform.claude.com > API keys | tickets and code | paid, add credit |
| GITHUB_TOKEN | GitHub (below) | issues and pull requests | free |
| OPENAI_API_KEY | platform.openai.com > API keys | audio uploads only | paid |

GitHub token: your photo > Settings > Developer settings > Personal access tokens >
Fine-grained tokens > Generate new token. Under Repository access choose
"Only select repositories" and pick ONE practice repository. Under Permissions set
Contents, Issues and Pull requests to "Read and write". Copy the token.

The practice repository is the one the app changes. It is NOT the app's own
repository. Make a new one, tick "Add a README", and add a small index.html
with a typo in it, for example a button that says "Sumbit".

## 2. Upload the app's code to GitHub
1. New repository > name it `meeting-to-code` > Create.
2. Click "uploading an existing file".
3. Unzip the project, select everything INSIDE the folder and drag it in.
4. Commit changes. Check that `Dockerfile` is at the top level.

## 3. Deploy on Render
1. Sign up at render.com with GitHub.
2. New > Web Service > choose `meeting-to-code`.
3. Language: Docker. Instance type: Free.
4. Add environment variables:
   - APP_PASSWORD = a long password you invent
   - SECRET_KEY = another long random string
   - ANTHROPIC_API_KEY, GITHUB_TOKEN
   - GITHUB_REPO = yourname/practice-repo  (not the full web address)
   - OPENAI_API_KEY (only for audio)
5. Do NOT add ALLOW_LOCAL.
6. Health Check Path: /health
7. Deploy and wait for "Live".

## 4. Try it
Log in with APP_PASSWORD. Paste sample/meeting.txt. Make tickets, approve the
typo ticket, draft the code, read the diff, open the pull request.

## Keeping your data
The free plan erases the database when the app sleeps, restarts or redeploys.
(GitHub issues and pull requests stay.) To keep data, use a paid instance, add a
disk mounted at /var/data, and set DATA_FOLDER=/var/data. If the app then can't
write to the disk, remove the two "useradd"/"USER" lines from the Dockerfile.

## If something breaks
- "GitHub said no (401/403/404)": check the token permissions and GITHUB_REPO.
- "Claude said no": check the key and that you have credit.
- Can't log in: APP_PASSWORD is missing.
- Practice mode banner: a variable is missing or misspelled.
