# Param 2 Embedding API (from the organisers)

Key and URL are in `.env.local` (`PARAM_API_KEY`, `PARAM_API_URL`). Never print or commit the key.

```sh
curl "$PARAM_API_URL" \
  -H "Authorization: Bearer $PARAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"param2-embedding","input":"Namaste from Param Embedding"}'
```

## Gotcha: 403 `error code: 1010`
Cloudflare in front of the API blocks some default User-Agents (confirmed: Python `urllib`'s default gets 403). It is not a key problem. Send an explicit header on every request:

```
User-Agent: param-client/1.0
```
