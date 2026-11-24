"""The migration helpers emit the fence SQL and can be reversed."""

from tenancy.rls import RLS_NOT_FORCED, company_unique, enable_rls, same_company_fk


def test_enable_rls_forces_by_default() -> None:
    """A fenced table gets ENABLE, FORCE and the tenant_isolation policy."""
    forward = [operation.sql for operation in enable_rls("unit")]
    assert forward[0] == "ALTER TABLE unit ENABLE ROW LEVEL SECURITY;"
    assert forward[1] == "ALTER TABLE unit FORCE ROW LEVEL SECURITY;"
    setting = "NULLIF(current_setting('app.company_id', true), '')::uuid"
    assert forward[2] == (
        "CREATE POLICY tenant_isolation ON unit "
        f"USING (company_id = {setting}) WITH CHECK (company_id = {setting});"
    )
    assert all(operation.reverse_sql for operation in enable_rls("unit"))


def test_enable_rls_without_force_and_with_other_column() -> None:
    """force=False omits FORCE; column= changes what the policy compares."""
    forward = [str(operation.sql) for operation in enable_rls("company", column="id")]
    assert "USING (id = " in forward[-1] and "WITH CHECK (id = " in forward[-1]

    unforced = [
        str(operation.sql) for operation in enable_rls("staff_user", force=False)
    ]
    assert len(unforced) == 2
    assert not any("FORCE" in sql for sql in unforced)
    assert RLS_NOT_FORCED == {"staff_user"}


def test_composite_key_helpers_name_their_constraints() -> None:
    """The unique key and the composite foreign key use the agreed names."""
    (unique,) = company_unique("unit")
    assert unique.sql == (
        "ALTER TABLE unit ADD CONSTRAINT unit_company_id_uniq UNIQUE (company_id, id);"
    )
    assert (
        unique.reverse_sql == "ALTER TABLE unit DROP CONSTRAINT unit_company_id_uniq;"
    )

    (foreign,) = same_company_fk("ownership", "unit_id", "unit")
    assert foreign.sql == (
        "ALTER TABLE ownership ADD CONSTRAINT ownership_unit_id_same_company "
        "FOREIGN KEY (company_id, unit_id) REFERENCES unit (company_id, id);"
    )
    assert foreign.reverse_sql == (
        "ALTER TABLE ownership DROP CONSTRAINT ownership_unit_id_same_company;"
    )
