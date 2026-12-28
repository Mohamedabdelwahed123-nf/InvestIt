# Put Invesit online

Everything runs on **one small server** with Docker: the website, the API, a refresh every evening
and Caddy, which gets the HTTPS certificate by itself. The software is free. Only the server and
the domain name cost money.

*En français : un seul serveur avec Docker suffit. Suivez les étapes 1 à 5 dans l'ordre. Les prix de
la Bourse restent cachés tant que vous n'avez pas l'autorisation.*

## Before you start

| You need | Why |
|---|---|
| A Linux server; 4 GB of memory is a careful choice without a local AI model | It builds and runs the site |
| A domain name whose DNS "A" record points to the server | HTTPS needs it |
| Ports 80 and 443 open, everything else closed except SSH | Visitors only use these two |
| Docker with the Compose plugin ([official steps](https://docs.docker.com/engine/install/)) | Runs the site |

Two decisions are yours:

1. **Exchange prices.** `EXCHANGE_ENABLED=false` hides the Bourse page, the exchange block, the
   monthly simulator and the background curve, and the API does not serve them. Turn it on only
   after IlBoursa or the exchange has agreed in writing.
2. **Who writes the answers.** `LLM_PROVIDER=fake` means no AI: a fixed text with the calculator's
   figures. It is free and nothing leaves the server. `ollama` needs several GB of memory more. A
   paid company needs a key, and the privacy page will name it.

Also ask a lawyer about the Tunisian data protection authority (INPDP) and the CMF's rules before
opening the site to everyone. The code cannot answer that.

## 1. Get the code

```bash
git clone <address of the repository> invesit && cd invesit
cp deploy/.env.example deploy/.env
nano deploy/.env          # at least SITE_ADDRESS
```

## 2. Build, then load the data once

```bash
make deploy-build
make deploy-data          # about 2 hours the first time: the CMF site asks for 10 s between files
```

It can be stopped and started again: files already downloaded are kept. A job that failed is named
on the last line. The site cannot start before the fund prices are there.

## 3. Start

```bash
make deploy
```

## 4. Check

```bash
bash deploy/check.sh https://your-domain
```

It opens every page, looks at the security headers and has one short conversation. The last line
must be `All good.` Then open the site on your own phone.

## 5. Watch it

Ask a monitoring service to open `https://your-domain/api/health` every five minutes and to write to
you when it does not answer 200.

## Every day

| To | Do |
|---|---|
| See what runs | `docker compose -f deploy/docker-compose.yml ps` |
| Read the messages | `docker compose -f deploy/docker-compose.yml logs --tail 100 api refresh` |
| Install a new version | `git pull && make deploy` |
| Go back | `git checkout <older commit> && make deploy` |
| Read the suggested products | `docker compose -f deploy/docker-compose.yml exec api python -m backend.market.refresh --suggestions` |
| Stop | `docker compose -f deploy/docker-compose.yml down` (never add `-v`: it deletes the data) |

Fresh prices arrive every evening after 19:00 without a restart. A restart ends the conversations in
progress: they are only kept in memory.

## Backup

Prices can be downloaded again. Votes and suggestions cannot: they are in `market.db`.

```bash
make deploy-backup        # writes backups/market-<date>.db on the server
```

Run it every week and copy the file somewhere else.

## Known limits

- One API process: conversations and limits live in its memory. Enough for a first public version,
  not for several servers.
- `MAX_CHATS` conversations are computed at once, the others wait.
- Inline scripts are allowed by the security policy, because the pages are prepared in advance. The
  site shows no HTML written by users.
