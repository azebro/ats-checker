# Using the API

Start the backend as described in the [backend guide](../backend/README.md).
The running API serves its interactive OpenAPI reference at
`http://localhost:8000/docs` and its schema at `http://localhost:8000/openapi.json`.
Those endpoints reflect the running version and are the reference for complete
request and response schemas.

## Validate a CV

`POST /api/v1/cv/validate` accepts multipart form data. Supply a PDF or DOCX
in `file`; `jd_text` and `market_profile` are optional. Files are limited to
5 MB and job descriptions to 50,000 characters. For example, using a synthetic
file:

```bash
curl -sS -X POST http://localhost:8000/api/v1/cv/validate \
  -F 'file=@candidate.docx' \
  -F 'market_profile=uk' \
  -F 'jd_text=Experience with Python and cloud platforms'
```

Processing happens during the request. A successful response includes
`job_id`, `access_token`, `status` and `result`. Store the token securely; it
is returned only once. Anyone holding it can access the associated job.

Use the token for job status and data requests:

```bash
curl -H "Authorization: Bearer $ACCESS_TOKEN" \
  "http://localhost:8000/api/v1/jobs/$JOB_ID"
curl -H "Authorization: Bearer $ACCESS_TOKEN" \
  "http://localhost:8000/api/v1/user/data/$JOB_ID"
curl -X DELETE -H "Authorization: Bearer $ACCESS_TOKEN" \
  "http://localhost:8000/api/v1/jobs/$JOB_ID"
```

Do not put real tokens into examples, logs or issue reports. Missing or invalid
credentials return 404. See the [privacy limitations](../index.md#current-limitations-and-privacy)
before using personal data.

## Other endpoints

| Endpoint | Purpose |
| --- | --- |
| `POST /api/v1/cv/simulate-ats` | Simulate selected ATS profiles; returns a job token. |
| `POST /api/v1/cover-letter/validate` | Validate a cover letter against supplied text. |
| `GET /api/v1/profiles` | List market profiles. |
| `GET /api/v1/ats-profiles` | List ATS simulation profiles. |
| `GET /api/v1/user/data/{job_id}/retention` | View the retention schedule for an authorised job. |
| `DELETE /api/v1/user/data/{job_id}` | Delete an authorised job and local audit events. |
| `GET /api/v1/privacy/policy` | Read the API's privacy information. |
| `GET /api/v1/health`, `/api/v1/health/ready`, `/api/v1/version` | Inspect service health, readiness and API version. |
| `GET /api/v1/cache/stats` | View cache statistics. |

Job deletion does not cancel in-flight processing or delete blobs, logs,
backups, custom caches or provider data. The frontend keeps job tokens in
session storage; a results URL alone is not sufficient to access a job.
