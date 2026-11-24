-- Applied to each database before its first migration, so every table the
-- owner role creates afterwards (Django's own included) is usable by the
-- app role, and by nothing else.
ALTER DEFAULT PRIVILEGES FOR ROLE homeagent_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO homeagent_app;
ALTER DEFAULT PRIVILEGES FOR ROLE homeagent_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO homeagent_app;
