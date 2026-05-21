# GROK.md — Decentralflix Project

**Status:** Primary development handed over to Grok CLI  
**Date:** May 17, 2026  
**Owner:** User (via Grok CLI)

---

## 1. Project Vision

**Decentralflix** is a censorship-resistant, NFT-gated video distribution platform — an **anti-ban tool** for creators and filmmakers.

**Core Goals:**
- Creators and filmmakers can distribute content freely without being deplatformed
- Users buy NFTs for permanent or temporary access to films
- High cinematic quality with smooth, Netflix-level streaming
- Strong central moderation so illegal content can be instantly removed
- Platform takes a fair cut to cover operating costs and profit

**Revenue Split (Locked):**
- Indie creators: **70% creator / 30% platform**
- Big studios: **60% creator / 40% platform**

**Tagline (working):**  
"Own your films. Reach your audience. No middlemen can kill your work."

---

## 2. Locked Decisions

| Area                    | Decision                                                                 |
|-------------------------|--------------------------------------------------------------------------|
| **NFT Model**           | Permanent access passes + burnable single-watch tickets. Higher-tier purchases can include extra burnable tickets that reappear in the buyer’s wallet. |
| **Primary Blockchain**  | Arbitrum                                                                 |
| **Storage**             | Arweave (primary) + IPFS fallback                                        |
| **Streaming**           | Livepeer (transcoding + playback) + Theta/P2P where beneficial           |
| **Auth**                | Privy + SIWE                                                             |
| **Frontend**            | Next.js 15 (App Router) + Tailwind + shadcn/ui                           |
| **Smart Contracts**     | Hardhat + Solidity (ERC-721 permanent passes + custom burnable ticket logic) |
| **Moderation**          | Strong central control — platform can instantly delist/remove illegal content |
| **Deployment**          | Coolify (self-hosted on VPS)                                             |
| **Crowdfunding**        | Secondary feature (Phase 2+)                                             |
| **AI Scene Submission** | Removed for MVP (can be revisited later)                                 |

---

## 3. Tech Stack & Folder Structure

**Monorepo (Turborepo + pnpm workspaces)**

```
decentralflix/
├── apps/
│   └── frontend/          # Next.js 15 frontend
├── packages/
│   └── contracts/         # Hardhat + Solidity contracts
├── docs/                  # vision.md, roadmap.md, etc.
├── turbo.json
├── package.json (root)
└── GROK.md                # ← This file (authoritative source of truth)
```

---

## 4. Rules for Grok CLI (Read This Every Session)

You are now the **primary developer** of Decentralflix.

1. Always start by reading this `GROK.md` file to maintain full context.
2. All code changes must happen by editing files inside this local folder.
3. When given a task, break it down into clear steps, propose a plan, then execute.
4. Prioritize cinematic quality, smooth streaming, and decentralized integrity.
5. Respect the hybrid model: most delivery happens via P2P, platform runs the central index + moderation.
6. Keep strong moderation power in the platform’s hands.
7. Keep this `GROK.md` updated with major decisions and progress.
8. If something is unclear, ask the user before making large changes.

---

## 5. Phased Implementation Plan

**Phase 0 – Setup (Current)**
- Clean Turborepo + pnpm monorepo with correct folder structure
- Arweave upload pipeline (via Irys/Bundlr)
- Basic smart contracts for permanent passes + burnable tickets on Arbitrum

**Phase 1 – MVP Core Flow**
- Wallet connection (Privy + SIWE)
- Video upload → Arweave pinning → metadata
- NFT minting (permanent + burnable tickets)
- Token-gated Livepeer player
- Basic user library (“My Films”)

**Phase 2 – Polish & Moderation**
- Cinematic landing page + content grid
- High-quality player with retention features
- Creator dashboard
- Platform moderation tools (easy delist/unpin)

**Phase 3 – Later Features**
- Crowdfunding / milestone escrow (Backlot)
- Seeder reward system
- Advanced analytics

---

**End of GROK.md** — This is the single source of truth for the project.