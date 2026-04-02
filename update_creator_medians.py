import os
import psycopg2
from datetime import datetime, timezone
from dateutil.relativedelta import relativedelta

BATCH_SIZE = 10000


def get_connection():
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )


def process_platform(conn, creator_ids, cutoff, platform_name):
    total = len(creator_ids)
    if total == 0:
        print(f"{platform_name}: no eligible creators, skipping.")
        return

    print(f"{platform_name}: {total} creators to process in batches of {BATCH_SIZE}.")
    total_updated = 0

    for batch_start in range(0, total, BATCH_SIZE):
        batch = creator_ids[batch_start: batch_start + BATCH_SIZE]

        with conn.cursor() as cur:
            # Single UPDATE per batch — PostgreSQL computes the medians directly.
            # Creators with no posts in the window are absent from the subquery
            # and therefore not touched (their columns remain NULL as required).
            cur.execute(
                """
                UPDATE galvor.creator_metadata cm
                SET
                    median_engagement_rate_recent  = stats.median_er,
                    median_engagement_depth_recent = stats.median_ed,
                    median_like_count_recent       = stats.median_lc,
                    median_comment_count_recent    = stats.median_cc,
                    median_view_count_recent       = stats.median_vc
                FROM (
                    SELECT
                        p.creator_id,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pm.engagement_rate)  AS median_er,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pm.engagement_depth) AS median_ed,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pm.like_count)       AS median_lc,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pm.comment_count)    AS median_cc,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pm.view_count)       AS median_vc
                    FROM galvor.post p
                    JOIN galvor.post_metric pm ON pm.media_id = p.media_id
                    WHERE p.creator_id = ANY(%s)
                      AND p.timestamp >= %s
                    GROUP BY p.creator_id
                ) stats
                WHERE cm.creator_id = stats.creator_id
                """,
                (batch, cutoff),
            )
            total_updated += cur.rowcount

        conn.commit()

        processed_so_far = min(batch_start + BATCH_SIZE, total)
        print(f"  {platform_name}: {processed_so_far}/{total} processed...")

    print(f"{platform_name}: done. Rows updated: {total_updated}")


def main():
    conn = get_connection()

    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        instagram_cutoff = now - relativedelta(months=3)
        youtube_cutoff = now - relativedelta(months=6)

        # Single query to fetch all eligible creators (have a metadata row, all 5 columns still NULL)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.id, c.platform
                FROM galvor.creator c
                JOIN galvor.creator_metadata cm ON cm.creator_id = c.id
                WHERE (c.platform ILIKE '%instagram%' OR c.platform ILIKE '%youtube%')
                  AND cm.median_engagement_rate_recent  IS NULL
                  AND cm.median_engagement_depth_recent IS NULL
                  AND cm.median_like_count_recent       IS NULL
                  AND cm.median_comment_count_recent    IS NULL
                  AND cm.median_view_count_recent       IS NULL
                """
            )
            creators = cur.fetchall()

        print(f"Eligible creators fetched: {len(creators)}")

        instagram_ids = [row[0] for row in creators if "instagram" in row[1].lower()]
        youtube_ids   = [row[0] for row in creators if "youtube"   in row[1].lower()]

        process_platform(conn, instagram_ids, instagram_cutoff, "Instagram")
        process_platform(conn, youtube_ids,   youtube_cutoff,   "YouTube")

        print("\n--- All done ---")

    except Exception as e:
        conn.rollback()
        print(f"\nERROR: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
