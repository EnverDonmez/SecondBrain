CREATE TABLE episode_review_day (
    day TEXT PRIMARY KEY,
    dirty INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0,
    utc_offset TEXT NOT NULL DEFAULT '',
    cursor_time TEXT,
    cursor_id TEXT,
    scanned INTEGER NOT NULL DEFAULT 0,
    technical INTEGER NOT NULL DEFAULT 0,
    exact_replay INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE episode_review_seen (
    day TEXT NOT NULL REFERENCES episode_review_day(day) ON DELETE CASCADE,
    digest BLOB NOT NULL,
    PRIMARY KEY(day,digest)
) WITHOUT ROWID;
CREATE INDEX episode_review_time ON events(tenant,occurred_at,id);
CREATE INDEX episode_review_ingest ON events(tenant,ingested_at);
CREATE INDEX episode_review_pending ON episode_review_day(done,dirty,day);
CREATE TRIGGER episode_review_dirty_reset AFTER UPDATE OF dirty ON episode_review_day
WHEN new.dirty=1 AND old.dirty=0 BEGIN
    DELETE FROM episode_review_seen WHERE day=new.day;
    UPDATE episode_review_day SET cursor_time=NULL,cursor_id=NULL WHERE day=new.day;
END;
CREATE TRIGGER episode_review_event_insert AFTER INSERT ON events WHEN new.tenant='local' BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE day=date(new.occurred_at,'localtime') AND dirty=0;
END;
CREATE TRIGGER episode_review_event_delete AFTER DELETE ON events WHEN old.tenant='local' BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE day=date(old.occurred_at,'localtime') AND dirty=0;
END;
CREATE TRIGGER episode_review_event_update AFTER UPDATE ON events
WHEN new.tenant='local' OR old.tenant='local' BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE day IN (date(old.occurred_at,'localtime'),date(new.occurred_at,'localtime')) AND dirty=0;
END;
CREATE TRIGGER episode_review_projection_insert AFTER INSERT ON episode_index BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE day=(SELECT date(occurred_at,'localtime') FROM events WHERE id=new.event_id AND tenant='local')
    AND dirty=0;
END;
CREATE TRIGGER episode_review_projection_delete AFTER DELETE ON episode_index BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE day=(SELECT date(occurred_at,'localtime') FROM events WHERE id=old.event_id AND tenant='local')
    AND dirty=0;
END;
CREATE TRIGGER episode_review_projection_update AFTER UPDATE ON episode_index BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE day=(SELECT date(occurred_at,'localtime') FROM events WHERE id=new.event_id AND tenant='local')
    AND dirty=0;
END;
CREATE TRIGGER episode_review_asset_insert AFTER INSERT ON event_assets BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
       JOIN event_assets a ON e.id=a.event_id WHERE a.asset_id=new.asset_id AND e.tenant='local');
END;
CREATE TRIGGER episode_review_asset_delete AFTER DELETE ON event_assets BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
        WHERE e.tenant='local' AND (e.id=old.event_id OR e.id IN
        (SELECT event_id FROM event_assets WHERE asset_id=old.asset_id)));
END;
CREATE TRIGGER episode_review_jobs_insert AFTER INSERT ON jobs WHEN new.kind='import' BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
       JOIN event_assets a ON e.id=a.event_id WHERE a.asset_id=new.dedup_key AND e.tenant='local');
END;
CREATE TRIGGER episode_review_jobs_delete AFTER DELETE ON jobs WHEN old.kind='import' BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
       JOIN event_assets a ON e.id=a.event_id WHERE a.asset_id=old.dedup_key AND e.tenant='local');
END;
CREATE TRIGGER episode_review_jobs_payload AFTER UPDATE OF payload ON jobs
WHEN new.kind='import' AND new.payload IS NOT old.payload BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
       JOIN event_assets a ON e.id=a.event_id WHERE a.asset_id=new.dedup_key AND e.tenant='local');
END;
CREATE TRIGGER episode_review_clip_insert AFTER INSERT ON clip_receipts BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
       JOIN event_assets a ON e.id=a.event_id WHERE e.tenant='local' AND a.asset_id IN
       (SELECT asset_id FROM event_assets WHERE event_id=new.clip_id));
END;
CREATE TRIGGER episode_review_clip_delete AFTER DELETE ON clip_receipts BEGIN
    UPDATE episode_review_day SET dirty=1
    WHERE dirty=0 AND day IN (SELECT date(e.occurred_at,'localtime') FROM events e
       JOIN event_assets a ON e.id=a.event_id WHERE e.tenant='local' AND a.asset_id IN
       (SELECT asset_id FROM event_assets WHERE event_id=old.clip_id));
END;
