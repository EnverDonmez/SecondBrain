-- Observability is canonical audit evidence, not conversational retrieval input.
DROP TRIGGER context_events_insert;
DROP TRIGGER context_events_update;
DROP TRIGGER context_events_delete;
CREATE TRIGGER context_events_insert AFTER INSERT ON events
WHEN new.event_type NOT LIKE 'task.%' AND new.event_type NOT LIKE 'prevention.%' AND new.event_type NOT LIKE 'reliability.%'
BEGIN
 INSERT INTO context_clock VALUES(new.tenant,new.scope,new.sensitivity,'source',1)
 ON CONFLICT(tenant,scope,sensitivity,kind) DO UPDATE SET revision=revision+1;
END;
CREATE TRIGGER context_events_delete AFTER DELETE ON events
WHEN old.event_type NOT LIKE 'task.%' AND old.event_type NOT LIKE 'prevention.%' AND old.event_type NOT LIKE 'reliability.%'
BEGIN
 INSERT INTO context_clock VALUES(old.tenant,old.scope,old.sensitivity,'source',1)
 ON CONFLICT(tenant,scope,sensitivity,kind) DO UPDATE SET revision=revision+1;
END;
CREATE TRIGGER context_events_update AFTER UPDATE ON events BEGIN
 INSERT INTO context_clock SELECT old.tenant,old.scope,old.sensitivity,'source',1
 WHERE old.event_type NOT LIKE 'task.%' AND old.event_type NOT LIKE 'prevention.%' AND old.event_type NOT LIKE 'reliability.%'
 ON CONFLICT(tenant,scope,sensitivity,kind) DO UPDATE SET revision=revision+1;
 INSERT INTO context_clock SELECT new.tenant,new.scope,new.sensitivity,'source',1
 WHERE new.event_type NOT LIKE 'task.%' AND new.event_type NOT LIKE 'prevention.%' AND new.event_type NOT LIKE 'reliability.%'
 ON CONFLICT(tenant,scope,sensitivity,kind) DO UPDATE SET revision=revision+1;
END;
DELETE FROM episode_fts WHERE id IN (SELECT id FROM events WHERE event_type LIKE 'task.%' OR event_type LIKE 'prevention.%' OR event_type LIKE 'reliability.%');
DELETE FROM episode_index WHERE event_id IN (SELECT id FROM events WHERE event_type LIKE 'task.%' OR event_type LIKE 'prevention.%' OR event_type LIKE 'reliability.%');
