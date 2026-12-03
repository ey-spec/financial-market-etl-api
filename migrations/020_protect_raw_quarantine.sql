CREATE OR REPLACE TRIGGER trg_raw_quarantine_append_only
    BEFORE UPDATE OR DELETE ON raw.quarantine
    FOR EACH ROW EXECUTE FUNCTION raw.block_modification();

CREATE OR REPLACE TRIGGER trg_raw_quarantine_no_truncate
    BEFORE TRUNCATE ON raw.quarantine
    FOR EACH STATEMENT EXECUTE FUNCTION raw.block_modification();