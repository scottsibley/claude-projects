#!/bin/zsh
# Saves the Manager access token to ~/.zshenv (outside the repo) as MANAGER_API_KEY.
# The token is read silently: it is not echoed and not kept in shell history.
read -rs "T?Paste the Manager access token, then press Return: "
echo
[[ -z "$T" ]] && { echo "Nothing pasted; no change made."; exit 1; }
sed -i '' '/^export MANAGER_API_KEY=/d' ~/.zshenv 2>/dev/null
print -r -- "export MANAGER_API_KEY='$T'" >> ~/.zshenv
chmod 600 ~/.zshenv
unset T
echo "saved"
