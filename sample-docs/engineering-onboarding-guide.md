# Engineering Onboarding Guide
*Sample document — fictional company "Northwind Labs PH". Version 5.0. Owner: Platform Engineering.*

## 1. Development Setup
New engineers receive a laptop with **32 GB RAM**. Install Docker Desktop, Node.js **22 LTS**, Python **3.12**, and the internal CLI `nw`. Clone the monorepo and run `make bootstrap`; the first build takes about **20 minutes**. Request GitHub and cloud access through the IT portal on day one.

## 2. Pull Request Review Rules
Every pull request needs at least **2 approving reviews**, one of them from a code owner. PRs should stay under **400 changed lines**; larger changes must be split or pre-approved by the tech lead. Reviewers are expected to respond within **1 business day**. Squash merging is the default and the PR title must follow Conventional Commits.

## 3. CI/CD Quality Gates
A PR can merge only when: all unit and integration tests pass, line coverage of changed code is at least **80%**, the SAST scan has zero high-severity findings, and the container image scan has no critical CVEs. The main branch deploys automatically to staging after every merge.

## 4. Staging and Production Windows
Production deployments happen **Tuesday to Thursday, 10:00 AM to 4:00 PM Asia/Manila time**. No production deploys on Fridays, weekends, or public holidays without an approved change request. Every release must soak in staging for at least **24 hours**. Rollbacks must be possible within **15 minutes** using the previous image tag.

## 5. First-Week Checklist
Complete security awareness training, pair with your onboarding buddy, ship one small PR, and read the incident runbook.
