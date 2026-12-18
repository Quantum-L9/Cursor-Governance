# Lane 1 — owner admission packet

Status: BLOCKED

The packet is `policies/OWNER_ADMISSION_PACKET.md` on the `.github` worktree
`agent/cursor/org-authority-admission`. The admitted subject is the merged
4.1.0 policy. `admission-trust.yaml` stays empty until the owner supplies the
raw Ed25519 public key.

Minimum owner action: place the public key, sign
`ec3f5c6734530a3a90438a80827ebd8edd876734`, and authorize digest
`fdb3a6d45af46f237470671b57873557301f1261679d67c352cda5a81661b59c`.

Independent consumer lanes continue in preparatory mode. No unsigned release
is published as verified.
