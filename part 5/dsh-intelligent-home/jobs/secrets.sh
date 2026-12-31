#!/bin/sh
# secrets.sh: every job sources this file first, and then asks for only the secrets that it needs.
# The only secret that we put on this Mac ourselves is the 1Password service-account token, and it is
# in the macOS Keychain of the home user, not in a file. 1Password holds everything else.
#
#   . "$HOME_DIR/jobs/secrets.sh"
#   OPENROUTER_API_KEY="$(secret 'OpenRouter home')" || exit 78
#   export OPENROUTER_API_KEY
#
# Like a Java method that throws: when 1Password does not answer, secret returns a non-zero status,
# and the "|| exit 78" in the caller stops the job before it can run with an empty key.
OP_SERVICE_ACCOUNT_TOKEN="$(security find-generic-password -s home-op-token -w)" || {
  echo "secrets.sh: no 1Password token in the Keychain (service home-op-token)" >&2; exit 78; }
export OP_SERVICE_ACCOUNT_TOKEN

secret() {   # secret '<item name>': print the password field of 1 item in the vault named Home
  op read "op://Home/$1/password" || { echo "secrets.sh: 1Password did not return '$1'" >&2; return 1; }
}
