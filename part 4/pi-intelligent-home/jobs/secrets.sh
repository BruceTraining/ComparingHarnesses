#!/bin/sh
# secrets.sh: every job that needs a secret sources this file first, and then it asks for only those secrets.
# The only secret on the Mac is the 1Password service-account token, and it lives in the macOS Keychain
# of the home user, not in a file. 1Password holds everything else. A job uses it like this:
#
#   . "$HOME_DIR/jobs/secrets.sh"
#   OPENROUTER_API_KEY="$(secret OpenRouter)" || exit 1
#   export OPENROUTER_API_KEY; unset OP_SERVICE_ACCOUNT_TOKEN
#
# Like a Java method that throws: when 1Password does not answer, secret returns a non-zero status,
# and the "|| exit 1" in the job stops it before it can run with an empty key.
OP_SERVICE_ACCOUNT_TOKEN="$(security find-generic-password -s home-op-token -w)" || {
  echo "secrets.sh: no 1Password token in the Keychain (service home-op-token)" >&2; exit 1; }
export OP_SERVICE_ACCOUNT_TOKEN

secret() {   # secret '<item name>': print the credential field of 1 item in the vault named Home
  op read "op://Home/$1/credential" || { echo "secrets.sh: 1Password did not return '$1'" >&2; return 1; }
}
