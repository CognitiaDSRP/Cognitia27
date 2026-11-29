"""Transform legacy Catalyst schema to the authenticated checkout model.

Revision ID: 3a1f6f90c5e2
Revises: ff53e8a76b78

This migration is deliberately fail-fast: it requires Supabase auth.users and a
matching auth account for every legacy user. It never discards unmatched users.
"""
from alembic import op
import sqlalchemy as sa

revision = "3a1f6f90c5e2"
down_revision = "ff53e8a76b78"
branch_labels = None
depends_on = None


def _execute_script(script: str) -> None:
    """Execute one SQL statement at a time (psycopg3 rejects prepared batches)."""
    statements = []
    start = 0
    in_quote = False
    in_dollar = False
    i = 0
    while i < len(script):
        if script.startswith("$$", i) and not in_quote:
            in_dollar = not in_dollar
            i += 2
            continue
        char = script[i]
        if char == "'" and not in_dollar:
            if in_quote and i + 1 < len(script) and script[i + 1] == "'":
                i += 2
                continue
            in_quote = not in_quote
        elif char == ";" and not in_quote and not in_dollar:
            statement = script[start:i].strip()
            if statement:
                statements.append(statement)
            start = i + 1
        i += 1
    tail = script[start:].strip()
    if tail:
        statements.append(tail)
    for statement in statements:
        op.execute(statement)


def upgrade() -> None:
    _execute_script("""
    DO $$ BEGIN
      IF to_regclass('auth.users') IS NULL THEN
        RAISE EXCEPTION 'Supabase auth.users is required; migrate/authenticate legacy users before upgrading';
      END IF;
      IF EXISTS (SELECT 1 FROM users u LEFT JOIN auth.users a ON lower(a.email)=lower(u.unstop_email) WHERE a.id IS NULL) THEN
        RAISE EXCEPTION 'Some legacy users have no matching Supabase auth account. Resolve identity mappings before migration.';
      END IF;
    END $$;
    CREATE TEMP TABLE _user_map(old_id integer PRIMARY KEY, new_id uuid NOT NULL) ON COMMIT DROP;
    INSERT INTO _user_map SELECT u.id, a.id FROM users u JOIN auth.users a ON lower(a.email)=lower(u.unstop_email);

    -- Drop legacy FKs while user ids and event table names change.
    DO $$ DECLARE c record; BEGIN
      FOR c IN SELECT conrelid::regclass AS t, conname FROM pg_constraint
        WHERE contype='f' AND confrelid IN ('users'::regclass, 'events'::regclass, 'teams'::regclass)
      LOOP EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', c.t, c.conname); END LOOP;
    END $$;

    ALTER TABLE users ADD COLUMN user_id uuid;
    UPDATE users u SET user_id=m.new_id FROM _user_map m WHERE u.id=m.old_id;
    ALTER TABLE users ALTER COLUMN user_id SET NOT NULL;
    ALTER TABLE users DROP CONSTRAINT users_pkey;
    ALTER TABLE users DROP COLUMN id, DROP COLUMN unstop_username, DROP COLUMN unstop_email,
      DROP COLUMN account_status, DROP COLUMN unstop_status;
    ALTER TABLE users ADD PRIMARY KEY(user_id);
    ALTER TABLE users ADD COLUMN first_name varchar(100) NOT NULL DEFAULT '';
    ALTER TABLE users ADD COLUMN last_name varchar(100) NOT NULL DEFAULT '';
    ALTER TABLE users ADD COLUMN phone varchar(30);
    ALTER TABLE users ADD COLUMN email varchar(255);
    ALTER TABLE users ADD COLUMN university_id varchar(100);
    ALTER TABLE users ADD COLUMN school_name varchar(200);
    ALTER TABLE users ADD COLUMN uid varchar(255);
    ALTER TABLE users ADD COLUMN role varchar(20) NOT NULL DEFAULT 'user';
    ALTER TABLE users ADD COLUMN account_status varchar(20) NOT NULL DEFAULT 'active';
    UPDATE users u SET email=lower(a.email) FROM auth.users a WHERE a.id=u.user_id;
    UPDATE users u SET
      first_name=coalesce(a.raw_user_meta_data->>'first_name', split_part(coalesce(a.raw_user_meta_data->>'full_name',''), ' ', 1), ''),
      last_name=coalesce(a.raw_user_meta_data->>'last_name', nullif(substr(coalesce(a.raw_user_meta_data->>'full_name',''), position(' ' in coalesce(a.raw_user_meta_data->>'full_name','')) + 1), ''), '')
      FROM auth.users a WHERE a.id=u.user_id;
    UPDATE users SET phone=phone_number, school_name=college_name;
    ALTER TABLE users DROP COLUMN phone_number, DROP COLUMN college_name;
    ALTER TABLE users ALTER COLUMN email SET NOT NULL;
    ALTER TABLE users ADD CONSTRAINT uq_users_email UNIQUE(email);
    CREATE UNIQUE INDEX uq_users_email_lower ON users(lower(email));
    ALTER TABLE users ADD CONSTRAINT uq_users_uid UNIQUE(uid);
    ALTER TABLE users ADD CONSTRAINT check_user_role CHECK(role IN ('user','admin'));
    ALTER TABLE users ADD CONSTRAINT check_user_account_status CHECK(account_status IN ('active','inactive'));
    ALTER TABLE users ADD CONSTRAINT fk_users_auth FOREIGN KEY(user_id) REFERENCES auth.users(id) ON DELETE CASCADE;

    -- Re-key facilities_availed and preserve its rows.
    ALTER TABLE facilities_availed ADD COLUMN user_uuid uuid;
    UPDATE facilities_availed f SET user_uuid=m.new_id FROM _user_map m WHERE f.user_id=m.old_id;
    ALTER TABLE facilities_availed DROP COLUMN user_id;
    ALTER TABLE facilities_availed RENAME COLUMN user_uuid TO user_id;
    ALTER TABLE facilities_availed ADD CONSTRAINT fk_facilities_availed_user FOREIGN KEY(user_id) REFERENCES users(user_id);

    ALTER TABLE events RENAME COLUMN id TO event_id;
    ALTER TABLE events RENAME COLUMN registration_start TO registration_start_date;
    ALTER TABLE events RENAME COLUMN registration_end TO registration_end_date;
    ALTER TABLE events DROP COLUMN unstop_url;
    """)
    # Convert all legacy user foreign keys through the temporary mapping.
    _execute_script("""
    DO $$ DECLARE tbl text; BEGIN
      FOREACH tbl IN ARRAY ARRAY['event_registrations','team_info','transactions'] LOOP
        EXECUTE format('ALTER TABLE %I ADD COLUMN user_uuid uuid', tbl);
        EXECUTE format('UPDATE %I x SET user_uuid=m.new_id FROM _user_map m WHERE x.user_id=m.old_id', tbl);
        EXECUTE format('ALTER TABLE %I DROP COLUMN user_id', tbl);
        EXECUTE format('ALTER TABLE %I RENAME COLUMN user_uuid TO user_id', tbl);
      END LOOP;
    END $$;
    ALTER TABLE teams ADD COLUMN leader_uuid uuid;
    UPDATE teams t SET leader_uuid=m.new_id FROM _user_map m WHERE t.leader_id=m.old_id;
    ALTER TABLE teams DROP COLUMN leader_id;
    ALTER TABLE teams RENAME COLUMN leader_uuid TO leader_id;
    ALTER TABLE event_registrations RENAME TO registration;
    ALTER TABLE registration DROP CONSTRAINT IF EXISTS event_registrations_pkey;
    ALTER TABLE registration ADD COLUMN registration_id bigint GENERATED BY DEFAULT AS IDENTITY;
    ALTER TABLE registration ADD PRIMARY KEY(registration_id);
    ALTER TABLE registration ADD COLUMN status varchar(30) NOT NULL DEFAULT 'verified';
    ALTER TABLE registration ADD CONSTRAINT check_registration_status CHECK(status IN ('awaiting_verification','verified','rejected'));
    ALTER TABLE registration ADD CONSTRAINT uq_registration_event_user UNIQUE(event_id,user_id);
    ALTER TABLE registration ADD CONSTRAINT fk_registration_event FOREIGN KEY(event_id) REFERENCES events(event_id) ON DELETE RESTRICT;
    ALTER TABLE registration ADD CONSTRAINT fk_registration_user FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE RESTRICT;

    ALTER TABLE teams RENAME TO team;
    ALTER TABLE team RENAME COLUMN id TO team_id;
    ALTER TABLE team ADD COLUMN team_name varchar(120);
    UPDATE team t SET team_name=(SELECT e.name || ' Team ' || t.team_id FROM events e WHERE e.event_id=t.event_id);
    ALTER TABLE team ALTER COLUMN team_name SET NOT NULL;
    ALTER TABLE team ADD COLUMN join_code varchar(16);
    UPDATE team t SET join_code=(
      SELECT string_agg(substr('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', (get_byte(uuid_send(gen_random_uuid()), n) % 32) + 1, 1), '')
      FROM generate_series(0,6) AS gs(n)
    );
    ALTER TABLE team ALTER COLUMN join_code SET NOT NULL;
    ALTER TABLE team ADD CONSTRAINT uq_team_join_code UNIQUE(join_code);
    ALTER TABLE team ADD CONSTRAINT uq_team_event_leader UNIQUE(event_id,leader_id);
    ALTER TABLE team ADD CONSTRAINT fk_team_event FOREIGN KEY(event_id) REFERENCES events(event_id) ON DELETE RESTRICT;
    ALTER TABLE team ADD CONSTRAINT fk_team_leader FOREIGN KEY(leader_id) REFERENCES users(user_id) ON DELETE RESTRICT;

    INSERT INTO team_info(team_id,user_id)
      SELECT t.team_id,t.leader_id FROM team t
      WHERE NOT EXISTS (SELECT 1 FROM team_info ti WHERE ti.team_id=t.team_id AND ti.user_id=t.leader_id);
    ALTER TABLE team_info DROP CONSTRAINT team_info_pkey;
    ALTER TABLE team_info DROP CONSTRAINT uq_team_info;
    ALTER TABLE team_info DROP COLUMN id;
    ALTER TABLE team_info ADD PRIMARY KEY(team_id,user_id);
    ALTER TABLE team_info ADD CONSTRAINT fk_team_info_team FOREIGN KEY(team_id) REFERENCES team(team_id) ON DELETE CASCADE;
    ALTER TABLE team_info ADD CONSTRAINT fk_team_info_user FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE RESTRICT;
    """)
    _execute_script("""
    ALTER TABLE transactions RENAME TO transaction_logs;
    ALTER TABLE transaction_logs RENAME COLUMN id TO transaction_id;
    ALTER TABLE transaction_logs RENAME COLUMN paid_at TO timestamp;
    ALTER TABLE transaction_logs DROP COLUMN method;
    ALTER TABLE transaction_logs ADD COLUMN payment_image_url varchar(1000);
    ALTER TABLE transaction_logs ADD COLUMN order_id varchar(64);
    UPDATE transaction_logs SET order_id='LEGACY-' || transaction_id::text;
    ALTER TABLE transaction_logs ALTER COLUMN order_id SET NOT NULL;
    ALTER TABLE transaction_logs ADD COLUMN order_status varchar(32) NOT NULL DEFAULT 'awaiting_verification';
    ALTER TABLE transaction_logs ALTER COLUMN utr DROP NOT NULL;
    ALTER TABLE transaction_logs ADD CONSTRAINT uq_transaction_order UNIQUE(order_id);
    ALTER TABLE transaction_logs ADD CONSTRAINT fk_transaction_user FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE RESTRICT;
    ALTER TABLE transaction_logs ADD CONSTRAINT check_transaction_status CHECK(order_status IN ('pending','awaiting_verification','verified','rejected'));

    CREATE TABLE checkout_orders (
      order_id varchar(64) PRIMARY KEY,
      user_id uuid NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
      event_ids json NOT NULL,
      team_names json NOT NULL DEFAULT '{}',
      amount numeric(10,2) NOT NULL CHECK(amount > 0),
      status varchar(32) NOT NULL DEFAULT 'pending',
      created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX ix_checkout_orders_user_id ON checkout_orders(user_id);
    CREATE INDEX ix_registration_user_event ON registration(user_id,event_id);
    CREATE INDEX ix_team_info_user_id ON team_info(user_id);
    CREATE INDEX ix_transaction_logs_user_id ON transaction_logs(user_id);
    CREATE INDEX ix_transaction_logs_order_id ON transaction_logs(order_id);
    CREATE UNIQUE INDEX ix_team_join_code ON team(join_code);

    ALTER TABLE users ENABLE ROW LEVEL SECURITY;
    CREATE POLICY users_select_self ON users FOR SELECT TO authenticated USING (auth.uid() = user_id);
    CREATE POLICY users_update_self ON users FOR UPDATE TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    REVOKE UPDATE ON users FROM authenticated;
    GRANT UPDATE(phone, school_name) ON users TO authenticated;
    ALTER TABLE events ENABLE ROW LEVEL SECURITY;
    CREATE POLICY events_read_published ON events FOR SELECT TO anon, authenticated USING (status = 'published');
    ALTER TABLE registration ENABLE ROW LEVEL SECURITY;
    CREATE POLICY registration_select_self ON registration FOR SELECT TO authenticated USING (auth.uid() = user_id);
    ALTER TABLE team ENABLE ROW LEVEL SECURITY;
    CREATE POLICY team_select_member ON team FOR SELECT TO authenticated
      USING (leader_id = auth.uid() OR EXISTS (SELECT 1 FROM team_info ti WHERE ti.team_id = team.team_id AND ti.user_id = auth.uid()));
    ALTER TABLE team_info ENABLE ROW LEVEL SECURITY;
    CREATE POLICY team_info_select_self ON team_info FOR SELECT TO authenticated USING (user_id = auth.uid());
    ALTER TABLE transaction_logs ENABLE ROW LEVEL SECURITY;
    CREATE POLICY transaction_select_self ON transaction_logs FOR SELECT TO authenticated USING (user_id = auth.uid());
    ALTER TABLE checkout_orders ENABLE ROW LEVEL SECURITY;
    CREATE POLICY checkout_select_self ON checkout_orders FOR SELECT TO authenticated USING (user_id = auth.uid());
    """)


def downgrade() -> None:
    raise RuntimeError("This data migration is intentionally irreversible; restore a pre-migration backup to roll back.")
