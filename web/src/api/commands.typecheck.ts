// Type-checked by `tsc --noEmit` and never run or imported. It calls each of
// the 14 command operations once with a valid body and once with a wrong
// payload. If the server's payload types and the generated schema drift
// apart, a valid call stops compiling; if the types stop being checked at
// all, a `@ts-expect-error` line finds no error and that fails too.
import { api } from "./client";

const key = "9f1c2a4e-typecheck";
const id = "01960000-0000-7000-8000-000000000001";

export async function commandBodiesTypeCheck() {
  // create_association. The server defaults fiscal_year_start_month to 1,
  // but openapi-typescript types a field that has a default as required, so
  // the screens always send it.
  const association = await api.POST("/api/commands/create_association", {
    body: {
      idempotency_key: key,
      payload: {
        name: "Abbott Townhomes",
        kind: "townhome",
        state: "TX",
        fiscal_year_start_month: 1,
      },
    },
  });
  // The 200 body is typed with the command's own result.
  const associationId: string | undefined =
    association.data?.result.association_id;
  // Every other status shares one error body.
  const errorCode: string | undefined = association.error?.error_code;
  await api.POST("/api/commands/create_association", {
    body: {
      idempotency_key: key,
      payload: {
        name: "Abbott Townhomes",
        // @ts-expect-error kind is hoa, condo or townhome
        kind: "coop",
        state: "TX",
        fiscal_year_start_month: 1,
      },
    },
  });

  // create_unit
  await api.POST("/api/commands/create_unit", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        label: "101",
        street: "101 Abbott Way",
        city: "Springfield",
        postal_code: "00000",
      },
    },
  });
  await api.POST("/api/commands/create_unit", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error label is text
        label: 101,
        street: "101 Abbott Way",
        city: "Springfield",
        postal_code: "00000",
      },
    },
  });

  // create_person
  await api.POST("/api/commands/create_person", {
    body: {
      idempotency_key: key,
      payload: { full_name: "Pat Example", email: null },
    },
  });
  await api.POST("/api/commands/create_person", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error full_name is required text
        full_name: null,
      },
    },
  });

  // set_ownership
  await api.POST("/api/commands/set_ownership", {
    body: {
      idempotency_key: key,
      payload: { unit_id: id, person_ids: [id], start_date: "2026-01-01" },
    },
  });
  await api.POST("/api/commands/set_ownership", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        // @ts-expect-error person_ids is a list of ids
        person_ids: id,
        start_date: "2026-01-01",
      },
    },
  });

  // set_residency
  await api.POST("/api/commands/set_residency", {
    body: {
      idempotency_key: key,
      payload: { unit_id: id, person_ids: [], start_date: "2026-01-01" },
    },
  });
  await api.POST("/api/commands/set_residency", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        person_ids: [],
        // @ts-expect-error start_date is a YYYY-MM-DD string
        start_date: 20260101,
      },
    },
  });

  // set_board_seat
  await api.POST("/api/commands/set_board_seat", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        person_id: id,
        title: "treasurer",
        start_date: "2026-01-01",
      },
    },
  });
  await api.POST("/api/commands/set_board_seat", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        person_id: id,
        // @ts-expect-error title is one of the five board titles
        title: "chair",
        start_date: "2026-01-01",
      },
    },
  });

  // create_vendor
  const vendor = await api.POST("/api/commands/create_vendor", {
    body: {
      idempotency_key: key,
      payload: { name: "Green Lawn Co", trade: "landscaping" },
    },
  });
  const vendorId: string | undefined = vendor.data?.result.vendor_id;
  await api.POST("/api/commands/create_vendor", {
    body: {
      idempotency_key: key,
      payload: {
        name: "Green Lawn Co",
        // @ts-expect-error trade is one of the 12 trades
        trade: "baking",
      },
    },
  });

  // update_vendor
  await api.POST("/api/commands/update_vendor", {
    body: {
      idempotency_key: key,
      payload: { vendor_id: id, is_active: false },
    },
  });
  await api.POST("/api/commands/update_vendor", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        // @ts-expect-error is_active is a boolean
        is_active: "no",
      },
    },
  });

  // assign_staff
  await api.POST("/api/commands/assign_staff", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, staff_user_id: id, assigned: true },
    },
  });
  await api.POST("/api/commands/assign_staff", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        staff_user_id: id,
        // @ts-expect-error assigned is a boolean
        assigned: "yes",
      },
    },
  });

  // create_agent
  await api.POST("/api/commands/create_agent", {
    body: { idempotency_key: key, payload: { name: "Intake Agent" } },
  });
  await api.POST("/api/commands/create_agent", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error name is text
        name: 7,
      },
    },
  });

  // set_autonomy_level
  await api.POST("/api/commands/set_autonomy_level", {
    body: {
      idempotency_key: key,
      payload: { command_name: "create_unit", level: "suggest" },
    },
  });
  await api.POST("/api/commands/set_autonomy_level", {
    body: {
      idempotency_key: key,
      payload: {
        command_name: "create_unit",
        // @ts-expect-error level is off, suggest or auto
        level: "full",
      },
    },
  });

  // set_spend_cap
  await api.POST("/api/commands/set_spend_cap", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, command_name: "pay_bill", cap_cents: 0 },
    },
  });
  await api.POST("/api/commands/set_spend_cap", {
    body: {
      idempotency_key: key,
      payload: {
        command_name: "pay_bill",
        // @ts-expect-error cap_cents is integer cents
        cap_cents: "100.00",
      },
    },
  });

  // approve_proposal
  const approval = await api.POST("/api/commands/approve_proposal", {
    body: { idempotency_key: key, payload: { proposal_id: id } },
  });
  const approved: "approved" | undefined = approval.data?.result.status;
  await api.POST("/api/commands/approve_proposal", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error proposal_id is an id string
        proposal_id: 42,
      },
    },
  });

  // reject_proposal
  await api.POST("/api/commands/reject_proposal", {
    body: {
      idempotency_key: key,
      payload: { proposal_id: id, reason: "Not this quarter" },
    },
  });
  await api.POST("/api/commands/reject_proposal", {
    body: {
      idempotency_key: key,
      payload: {
        proposal_id: id,
        // @ts-expect-error reason is text
        reason: 5,
      },
    },
  });

  return { associationId, errorCode, vendorId, approved };
}
