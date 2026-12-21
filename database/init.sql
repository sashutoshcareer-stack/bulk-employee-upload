\getenv app_password APP_DB_PASSWORD
CREATE ROLE employee_app LOGIN PASSWORD :'app_password';
GRANT CREATE ON DATABASE employees TO employee_app;
CREATE SCHEMA employee_app AUTHORIZATION employee_app;
