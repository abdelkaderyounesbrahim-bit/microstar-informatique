\getenv admin_user POSTGRES_USER
\getenv new_password POSTGRES_PASSWORD
SELECT format('ALTER ROLE %I WITH PASSWORD %L', :'admin_user', :'new_password')
\gexec
