# Creator Median Metrics Updater

One-time script that calculates median engagement metrics from recent posts for each creator and populates the corresponding columns in `galvor.creator_metadata`.

## What it does

For every creator in `galvor.creator` that has an existing row in `galvor.creator_metadata` with unpopulated metric columns, the script:

- Looks up their recent posts in `galvor.post` within the platform-specific time window:
  - **Instagram** — last 3 months
  - **YouTube** — last 6 months
- Fetches per-post metrics from `galvor.post_metric`
- Calculates the **median** for each metric across all posts in the window
- Updates the following columns in `galvor.creator_metadata`:
  - `median_engagement_rate_recent`
  - `median_engagement_depth_recent`
  - `median_like_count_recent`
  - `median_comment_count_recent`
  - `median_view_count_recent`

**Skip conditions:**
- Creator has no row in `creator_metadata` → skipped
- Any of the 5 columns already have a value → skipped (safe to re-run)
- Creator has no posts in the time window → columns remain `NULL`

## Setup

### 1. Install dependencies

```bash
pip3 install -r requirements.txt
```

### 2. Configure environment variables

Copy the example env file and fill in your database credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```
DB_HOST=your_host
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_username
DB_PASSWORD=your_password
```

> Never commit `.env` to version control.

### 3. Run the script

```bash
export $(cat .env | xargs) && python3 update_creator_medians.py
```

## Configuration

| Variable | Location | Default | Description |
|---|---|---|---|
| `BATCH_SIZE` | top of `update_creator_medians.py` | `10000` | Creators processed per DB transaction. Adjust based on DB capacity. |

## Output

The script prints live progress per batch and a summary at the end, e.g.:

```
Eligible creators fetched: 200000
Instagram: 120000 creators to process in batches of 10000.
  Instagram: 10000/120000 processed...
  Instagram: 20000/120000 processed...
  ...
Instagram: done. Rows updated: 118432
YouTube: 80000 creators to process in batches of 10000.
  ...
YouTube: done. Rows updated: 76201

--- All done ---
```

## Table dependencies

| Table | Role |
|---|---|
| `galvor.creator` | Source of creator IDs and platform |
| `galvor.post` | Posts filtered by `creator_id` and `timestamp` |
| `galvor.post_metric` | Per-post metrics linked via `media_id` |
| `galvor.creator_metadata` | Target table — columns updated by this script |
