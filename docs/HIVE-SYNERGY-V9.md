# Hive Synergy V9 — Cognition and Authenticated Mesh

**Status:** implementation candidate; promotion requires CI and operator review.  
**Runtime:** Python 3.10+ standard library; optional cryptography package for AES-GCM envelopes.

## System composition

~~~text
Samsung / Termux                  Crostini / Debian
       │                                  │
       └──── encrypted file envelope ─────┘
                       │
              NEXUS MESH PROTOCOL 9
                       │
        ┌──────────────┼──────────────┐
        │              │              │
      RAVEN           EYTE           ADAM
     observe        interpret       validate
        │              │              │
        └──────────────┼──────────────┘
                       │
             bounded task proposals
                       │
          read-only allowlist executor
                       │
           hash-chain evidence ledger
                       │
               Gaia factory gate
                       │
             review → CI → release
~~~

## TriforceSynergy responsibilities

- **RAVEN:** captures host facts and observations. It does not issue commands.
- **EYTE:** interprets observations into bounded signals. It does not authorize execution.
- **ADAM:** applies Observe → Propose → Validate → Promote. It rejects unknown actions and executable payload fields.
- **NEXUS:** owns node identity, local queue, authenticated transport envelopes, and event receipts.
- **GAIA:** owns factory scheduling, CI, packaging, and release evidence.
- **CRYPTIC:** supplies authorized discovery adapters; it remains read-only by default.
- **STRIPE:** remains a separate economic boundary. Payment, webhook, and entitlement events must be authenticated and idempotent; the cognition executor cannot create charges, transfer funds, change products, or grant entitlements.

## V8 → V9 hardening

V8's shared-folder JSON task queue and locally generated AES-CBC key were not a safe cross-device trust design. Independent local keys do not interoperate, and unauthenticated CBC does not protect message integrity. V9 therefore uses:

1. AES-256-GCM with a 32-byte key supplied out-of-band;
2. explicit sender allowlisting via NEXUS_HIVE_TRUSTED_NODES;
3. no embedded keys, passwords, API tokens, or signing material;
4. a strict protocol version and authenticated associated data;
5. declarative tasks only—no shell, scripts, arbitrary paths, or free-form commands;
6. a hash-chained JSONL ledger that detects edits but is not claimed to be immutable against a privileged host administrator.

## Installation

On Crostini:

~~~bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git jq openssl ca-certificates
python3 -m venv ~/.venvs/hive-v9
~/.venvs/hive-v9/bin/pip install cryptography
~~~

On Samsung Termux:

~~~bash
pkg update
pkg install -y python git openssl jq
python -m pip install --user cryptography
~~~

Run from the repository root:

~~~bash
PYTHONPATH=. python3 -m gaia.nexus.hive_synergy_v9 status
PYTHONPATH=. python3 -m gaia.nexus.hive_synergy_v9 cycle
PYTHONPATH=. python3 -m gaia.nexus.hive_synergy_v9 cycle --execute-read-only
PYTHONPATH=. python3 -m gaia.nexus.hive_synergy_v9 verify-ledger
~~~

Default state directory: ~/.nexus/hive. Override with NEXUS_HIVE_HOME or --root.

## Cross-node encryption

Create one random 32-byte mesh key on a trusted administrative workstation and distribute it to enrolled nodes through a secure channel. Do not commit it or paste it into GitHub. Each node must set:

~~~bash
export NEXUS_HIVE_MESH_KEY_B64='BASE64_OF_32_RANDOM_BYTES'
export NEXUS_HIVE_TRUSTED_NODES='comma,separated,enrolled,sender-node-ids'
~~~

Create an encrypted envelope:

~~~bash
python3 -m gaia.nexus.hive_synergy_v9 seal payload.json payload.hive.enc.json
~~~

Open an envelope only after sender enrollment:

~~~bash
python3 -m gaia.nexus.hive_synergy_v9 open payload.hive.enc.json recovered.json
~~~

The same shared mesh key must be installed out-of-band on both peers. Sender identity allowlisting is an additional guard, not a replacement for key management. Rotate the mesh key if a node is lost or compromised.

## Cognition and autonomy boundary

The bundled planner has a deterministic rule-based fallback and an optional Gemini-over-Colab SSH proposal adapter. Enable it with NEXUS_HIVE_COGNITION_PROVIDER=gemini-colab and configure the existing NEXUS_COLAB_HOST SSH route. The adapter sends only a bounded host summary, records provider/model/output-digest evidence, accepts only the fixed read-only action allowlist, and falls back to deterministic planning on any provider or parsing failure. Model output must pass ADAM validation and never receives execution authority. The adapter is not active unless explicitly enabled and a provider receipt exists.

Only health_snapshot and tool_inventory are automatically executable in this release. Both are read-only. The Gemini adapter can select between these actions but cannot add new action types. Network scanning, repository writes, package installation, shell execution, Stripe operations, and production deployments are intentionally excluded from automatic execution.

## Verification

The unit suite checks:
- ledger chaining and tamper detection;
- rejection of unknown actions and executable fields;
- bounded task generation;
- read-only execution receipts.

Run:

~~~bash
PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_hive_synergy_v9.py' -v
~~~

A passing local test suite is not a production deployment. Require GitHub Actions checks, code review, node enrollment, and a live device smoke test before promotion.

## GitHub CLI installation on Crostini

The GitHub CLI executable is not the same package as the Python ghapi library. Install the official gh release archive you downloaded from GitHub; use tar for the .tar.gz asset.

~~~bash
set -euo pipefail
case "$(dpkg --print-architecture)" in
  amd64) GH_ASSET="linux_amd64" ;;
  arm64) GH_ASSET="linux_arm64" ;;
  *) echo "Unsupported Debian architecture"; exit 1 ;;
esac
ARCHIVE="$(ls -t "$HOME"/Downloads/gh_*_"$GH_ASSET".tar.gz 2>/dev/null | head -n 1 || true)"
test -n "$ARCHIVE" || { echo "Download the matching gh release archive into ~/Downloads first."; exit 1; }
mkdir -p "$HOME/.local/opt" "$HOME/.local/bin"
tar -xzf "$ARCHIVE" -C "$HOME/.local/opt"
GH_BIN="$(find "$HOME/.local/opt" -type f -path '*/bin/gh' -print -quit)"
test -x "$GH_BIN" || { echo "gh executable not found in archive"; exit 1; }
ln -sfn "$GH_BIN" "$HOME/.local/bin/gh"
mkdir -p "$HOME/.config/fish/conf.d"
printf '%s\n' 'fish_add_path -m "$HOME/.local/bin"' > "$HOME/.config/fish/conf.d/nexus-path.fish"
export PATH="$HOME/.local/bin:$PATH"
gh --version
gh auth login
~~~

Use ghapi only when Python code needs the GitHub REST API:

~~~bash
~/.venvs/hive-v9/bin/pip install ghapi
~~~

