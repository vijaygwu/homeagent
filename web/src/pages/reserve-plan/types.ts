// What the readings of a reserve plan answer and what is sent
// (docs/specs/f1-reserve-fund-planner.md, "The readings"): short names for
// the generated types.
import type { components } from "../../api/schema";

type Schemas = components["schemas"];

export type StartReading = Schemas["ReserveStartReading"];
export type Start = Schemas["ReserveStartOut"];
/** A fiscal year by the calendar year it starts in, and its months. */
export type PlanYearRef = Schemas["ReserveYearOut"];

/** What is sent to be worked out: the month and the inputs. */
export type WorkOutBody = Schemas["WorkOutReservePlanBody"];
export type WorkOutAnswer = Schemas["ReservePlanWorkedOut"];

export type Plan = Schemas["ReservePlanOut"];
export type Inputs = Schemas["ReserveInputsOut"];
export type Component = Schemas["ReserveComponentOut"];
export type PlanYear = Schemas["ReserveProjectedYearOut"];
export type Answer = Schemas["ReserveAnswerOut"];
export type Projection = Schemas["ReserveProjectionOut"];
export type Charge = Schemas["ReserveChargeOut"];
export type Waiting = Schemas["ReserveWaitingOut"];
export type Source = Schemas["ReserveSourceOut"];

export type PlanRow = Schemas["ReservePlanItemOut"];
export type PlanReading = Schemas["ReservePlanReading"];
export type Since = Schemas["ReserveSinceOut"];
