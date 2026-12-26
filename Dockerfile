# Cursor-Governance governance MCP + command center (ADR-0061, ADR-0062).
#
# One container, as l9-deploy renders one service per repository
# (l9-deploy src/l9_deploy/execution/compose.py):
#   - ops/container/entrypoint.sh binds the session, then starts the command
#     center collector (sole writer of the persistent volume) in the background,
#     then execs the governance MCP, which also serves the dashboard on 8787.
#
# Layout fixed by the entrypoint (docs/campaigns/cg-drain-12-16/lanes/CG-RELEASE-C2.md):
#   - governance tree at /opt/l9/cursor-governance with its locked .venv;
#   - Quantum-L9/.github at /opt/l9/authority/.github, a FULL checkout (the
#     verifiers refuse a shallow one) detached at the admitted revision, read-only;
#   - non-root user l9.
#
# Every input is pinned: the base by digest, uv and gh by sha256, Python
# dependencies by uv.lock hashes, the authority checkout by commit.

FROM python:3.12-slim@sha256:aa943ce411423c7582288f18707ff66eddcbaeb510502d747a72aeb34f30d159

# The authority revision is not set here: it is read from the governance tree's
# own operating-plane lock (generated/governance/operating_plane_v2/bundle.lock.json),
# so a lock bump moves the image with no edit to this file.
ARG UV_VERSION=0.13.8
ARG UV_WHEEL_SHA256=e18a57b8b352eb7c8feb317b9f6f533c8f0ad9673fd6cf34bbe3cf1a9f6a8984
ARG GH_VERSION=2.106.1
ARG GH_SHA256=1bbab1a7006c882dcfb729ea48dd592958b0a681b38da26692018f941955266d
# Core's container-release passes the source commit here (OCI label only).
ARG SOURCE_REVISION=unknown

LABEL org.opencontainers.image.title="cursor-governance" \
      org.opencontainers.image.revision="${SOURCE_REVISION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_PYTHON_DOWNLOADS=never \
    L9_GOVERNANCE_ROOT=/opt/l9/cursor-governance \
    L9_AUTHORITY_ROOT=/opt/l9/authority/.github

# git: the session binding and the governance tools read git state.
# ca-certificates/curl: the gh download below and the collector's HTTPS.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/*

# gh: the command center collector reads GitHub only through `gh api` (GET).
RUN curl --proto '=https' -fsSL -o /tmp/gh.tgz \
        "https://github.com/cli/cli/releases/download/v${GH_VERSION}/gh_${GH_VERSION}_linux_amd64.tar.gz" \
    && echo "${GH_SHA256}  /tmp/gh.tgz" | sha256sum -c - \
    && tar -xzf /tmp/gh.tgz -C /tmp \
    && install -m 0755 "/tmp/gh_${GH_VERSION}_linux_amd64/bin/gh" /usr/local/bin/gh \
    && rm -rf /tmp/gh.tgz "/tmp/gh_${GH_VERSION}_linux_amd64"

# uv, hash-pinned, only to install from uv.lock.
RUN printf 'uv==%s --hash=sha256:%s\n' "${UV_VERSION}" "${UV_WHEEL_SHA256}" > /tmp/uv.txt \
    && pip install --require-hashes --only-binary=:all: -r /tmp/uv.txt \
    && rm /tmp/uv.txt

# Authority checkout: full history, detached at the revision the operating-plane
# lock pins, and its HEAD proven to be that revision. Root-owned, so the runtime
# user cannot move it.
COPY generated/governance/operating_plane_v2/bundle.lock.json /tmp/operating-plane.lock.json
RUN revision="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["authority"]["revision"])' /tmp/operating-plane.lock.json)" \
    && git clone --no-checkout https://github.com/Quantum-L9/.github "${L9_AUTHORITY_ROOT}" \
    && git -C "${L9_AUTHORITY_ROOT}" checkout --detach "${revision}" \
    && test "$(git -C "${L9_AUTHORITY_ROOT}" rev-parse HEAD)" = "${revision}" \
    && rm /tmp/operating-plane.lock.json

WORKDIR /opt/l9/cursor-governance

# Dependencies first (cacheable layer): runtime dependencies only, exactly as
# uv.lock records them, never built from source.
COPY pyproject.toml uv.lock ./
RUN UV_PROJECT_ENVIRONMENT=/opt/l9/cursor-governance/.venv \
    uv sync --locked --no-build --no-cache --python /usr/local/bin/python3.12

# The governance tree (.dockerignore keeps out VCS, local state and caches).
COPY . .

# Every authority revision a bundle lock in this tree pins must be in the
# checkout, or a binding would fail at start instead of at build.
RUN for lock in generated/governance/*/bundle.lock.json; do \
      revision="$(python3 -c 'import json,sys; print((json.load(open(sys.argv[1])).get("authority") or {}).get("revision") or "")' "$lock")"; \
      [ -z "$revision" ] && continue; \
      git -C "${L9_AUTHORITY_ROOT}" cat-file -e "${revision}^{commit}" \
        || { echo "authority revision ${revision} (${lock}) is not in the checkout" >&2; exit 1; }; \
    done

# Root-owned code; the runtime user owns only the command center volume mount
# point. The checkouts are root-owned, so git must be told they are safe to read.
# Git checks ownership of both the work tree and its .git path (the verifier
# clones the authority checkout by path), so both are listed.
# /var/lib/l9/scratch is the scratch volume's mount point (TMPDIR and the
# admission evidence store; see ops/container/entrypoint.sh).
RUN git config --system --add safe.directory "${L9_AUTHORITY_ROOT}" \
    && git config --system --add safe.directory "${L9_AUTHORITY_ROOT}/.git" \
    && git config --system --add safe.directory /opt/l9/cursor-governance \
    && useradd --system --uid 10001 --user-group --home-dir /home/l9 --create-home l9 \
    && install -d -o l9 -g l9 -m 0750 /var/lib/l9/command-center \
    && install -d -o l9 -g l9 -m 0700 /var/lib/l9/scratch

# The same commit, for the governance MCP to report: the image carries no Git data.
ENV L9_SOURCE_REVISION="${SOURCE_REVISION}"

USER 10001:10001

EXPOSE 8787

# A cold first start re-derives every historical admission (minutes); later
# starts reuse the scratch volume's evidence.
HEALTHCHECK --interval=30s --timeout=5s --start-period=300s --retries=3 \
    CMD ["/opt/l9/cursor-governance/.venv/bin/python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8787/health', timeout=4).status == 200 else 1)"]

ENTRYPOINT ["/opt/l9/cursor-governance/ops/container/entrypoint.sh"]
