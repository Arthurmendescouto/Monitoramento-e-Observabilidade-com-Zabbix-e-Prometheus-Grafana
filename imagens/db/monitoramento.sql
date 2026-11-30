BEGIN;
SELECT pg_advisory_xact_lock(hashtext('cafeplanalto:zbx_monitor')) AS bloqueio
\gset

SELECT 'CREATE ROLE zbx_monitor LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'zbx_monitor')
\gexec

GRANT pg_monitor TO zbx_monitor;
COMMIT;
