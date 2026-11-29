// Type-checked by `tsc --noEmit` and never run or imported
// (docs/specs/u3-one-set-of-words.md, U3-2 and U3-12). It holds that the
// type refuses a table of the commands' phrases with a command left out or
// with a name no command has, and a record of a run's tasks with a task
// left out. If one of the two tables stops being checked against the
// generated schema, a `@ts-expect-error` line finds no error, and that
// fails too.
import { COMMAND_PHRASES } from "./commands";
import { TASKS } from "./pages/AgentRuns";

// The table with one command left out: the first of the action layer's, and
// then one of the four that are written outside it.
const { adopt_budget: _adoptBudget, ...withoutACommand } = COMMAND_PHRASES;
// @ts-expect-error a table that lacks `adopt_budget` is no table of the commands
export const oneCommandLeftOut: typeof COMMAND_PHRASES = withoutACommand;

const { take_portal_link: _takePortalLink, ...withoutALink } = COMMAND_PHRASES;
// @ts-expect-error a table that lacks `take_portal_link` is no table of the commands
export const oneNameLeftOut: typeof COMMAND_PHRASES = withoutALink;

// The table with a name no command has.
export const oneNameMore: typeof COMMAND_PHRASES = {
  ...COMMAND_PHRASES,
  // @ts-expect-error `launch_rocket` is the name of no command
  launch_rocket: { proposed: "Launch a rocket", done: "Launched a rocket" },
};

// A phrase is two forms, and neither can be left out.
export const oneFormLeftOut: typeof COMMAND_PHRASES = {
  ...COMMAND_PHRASES,
  // @ts-expect-error a command has a phrase for a thing done too
  close_period: { proposed: "Close a month" },
};

// The record of a run's tasks with one task left out: a task says whether
// it proposes, or the page does not compile.
const { propose_packet: _proposePacket, ...withoutATask } = TASKS;
// @ts-expect-error a record that lacks `propose_packet` says nothing of that task
export const oneTaskLeftOut: typeof TASKS = withoutATask;

// And a task cannot be named without saying whether it proposes.
export const oneTaskHalfSaid: typeof TASKS = {
  ...TASKS,
  // @ts-expect-error a task says whether it proposes
  read_email: { text: "Read the email" },
};

// What was left out is named so that the lines above compile.
export const leftOut = [_adoptBudget, _takePortalLink, _proposePacket];
