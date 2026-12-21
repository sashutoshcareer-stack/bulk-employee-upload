CREATE TABLE IF NOT EXISTS employees (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    identity_key text NOT NULL UNIQUE,
    first_name text NOT NULL, last_name text NOT NULL,
    dob text NOT NULL, gender text NOT NULL CHECK (gender IN ('M','F')),
    mobile text NOT NULL CHECK (mobile ~ '^[0-9]{10}$'),
    email text NOT NULL, department text NOT NULL, designation text NOT NULL,
    date_of_joining text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS uploads (
    id uuid PRIMARY KEY,
    filename text NOT NULL,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','processing','completed','failed')),
    total integer NOT NULL DEFAULT 0,
    processed integer NOT NULL DEFAULT 0,
    inserted integer NOT NULL DEFAULT 0,
    rejected integer NOT NULL DEFAULT 0,
    duplicate integer NOT NULL DEFAULT 0,
    message text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (processed = inserted + rejected + duplicate AND processed <= total)
);

CREATE TABLE IF NOT EXISTS upload_errors (
    upload_id uuid REFERENCES uploads ON DELETE CASCADE,
    line integer NOT NULL,
    original jsonb NOT NULL,
    errors text NOT NULL,
    PRIMARY KEY (upload_id, line)
);
