# Param 2 Embedding API (from the organisers)

Key and URL are in `.env.local` (`PARAM_API_KEY`, `PARAM_API_URL`). Never print or commit the key.

```sh
curl "$PARAM_API_URL" \
  -H "Authorization: Bearer $PARAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"param2-embedding","input":"Namaste from Param Embedding"}'
```
