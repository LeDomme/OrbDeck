# Security policy

## Supported versions

Use the latest published stable release for everyday use. Security fixes are prioritized for the current stable release and the active development version; older releases and historical beta builds are not maintained separately. See [Releases](https://github.com/LeDomme/OrbDeck/releases).

## Report a security problem privately

1. Open the [private vulnerability reporting page](https://github.com/LeDomme/OrbDeck/security/advisories/new).
2. Describe the problem, affected OrbDeck version (firmware and Home Assistant integration, if known), and how to reproduce it.
3. Remove passwords, API keys, Wi-Fi details, private addresses and personal data from screenshots, logs and examples. Use placeholders instead.
4. Submit the report privately. Please do not open a public issue or pull request containing vulnerability details or credentials.

The maintainer will review reports as time permits. There is no guaranteed response time or paid bug bounty. Ordinary bugs and feature requests belong in the public issue tracker.

## If you accidentally publish a credential

Revoke or change the credential immediately, even if the file was removed later. Removing a file does not erase its earlier Git history. Do not post the credential again in a report or log. Contact the maintainer privately if the exposure involves this repository.

## Using OrbDeck safely

Use unique ESPHome API encryption keys and OTA passwords for your own devices. Keep Wi-Fi credentials and local device configuration outside public repositories. API Data Sources may publish selected response values as Home Assistant sensor states; never select fields containing secrets. Keep Home Assistant backups private.
