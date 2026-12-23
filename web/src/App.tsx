import { useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router";
import { api, type StaffUser } from "./api/client";
import { AgentRuns } from "./pages/AgentRuns";
import { Associations } from "./pages/Associations";
import { AuditLog } from "./pages/AuditLog";
import { holdsText, letAllGo } from "./pages/add-document/drafts";
import { LEAVING } from "./pages/add-document/words";
import { ArchitecturalRequests } from "./pages/architectural-requests/ArchitecturalRequests";
import { Bank } from "./pages/Bank";
import { Bills } from "./pages/Bills";
import { BoardPacket } from "./pages/BoardPacket";
import { BoardPackets } from "./pages/BoardPackets";
import { BoardReports } from "./pages/BoardReports";
import { CloseDesk } from "./pages/CloseDesk";
import { Documents } from "./pages/Documents";
import { Inspections } from "./pages/Inspections";
import { InvoiceInbox } from "./pages/InvoiceInbox";
import { Owners } from "./pages/Owners";
import { OwnerEmails } from "./pages/owner-emails/OwnerEmails";
import { OwnerQuestions } from "./pages/owner-questions/OwnerQuestions";
import { Questionnaires } from "./pages/Questionnaires";
import { ReservePlan } from "./pages/reserve-plan/ReservePlan";
import { RuleSheet } from "./pages/rule-sheet/RuleSheet";
import { SignIn } from "./pages/SignIn";
import { Staff } from "./pages/Staff";
import { Statements } from "./pages/Statements";
import { Today } from "./pages/Today";
import { TrackRecord } from "./pages/TrackRecord";
import { TrialBalance } from "./pages/TrialBalance";
import { Vendor } from "./pages/Vendor";
import { Vendors } from "./pages/Vendors";
import { VendorSubmissions } from "./pages/vendor-submissions/VendorSubmissions";
import { Work } from "./pages/Work";
import { SESSION_KEY, useSession } from "./session";
import { Shell } from "./shell/Shell";

export function App() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const session = useSession();

  if (session.isPending) {
    return <p className="status">Loading…</p>;
  }
  if (session.isError) {
    return (
      <p className="status" role="alert">
        Could not reach the server. Reload the page to try again.
      </p>
    );
  }
  const user = session.data;

  function signedIn(staffUser: StaffUser) {
    // A document somebody began in this tab is of them alone.
    letAllGo();
    queryClient.setQueryData(SESSION_KEY, staffUser);
    navigate("/associations");
  }

  async function signOut() {
    // A document that is not saved goes with the session.
    if (holdsText() && !window.confirm(LEAVING)) {
      return;
    }
    await api.POST("/api/auth/logout");
    letAllGo();
    // Drop everything the last user loaded, then mark the session as ended.
    queryClient.removeQueries({
      predicate: (query) => query.queryKey[0] !== SESSION_KEY[0],
    });
    queryClient.setQueryData(SESSION_KEY, null);
    navigate("/signin");
  }

  function signedInPage(page: ReactNode) {
    if (!user) {
      // Router navigation, not a document reload.
      return <Navigate to="/signin" replace />;
    }
    return (
      <Shell label={user.label} onSignOut={signOut}>
        {page}
      </Shell>
    );
  }

  return (
    <Routes>
      <Route path="/signin" element={<SignIn onSignedIn={signedIn} />} />
      <Route path="/associations" element={signedInPage(<Associations />)} />
      <Route
        path="/associations/:associationId/trial-balance"
        element={signedInPage(<TrialBalance />)}
      />
      <Route
        path="/associations/:associationId/bills"
        element={signedInPage(<Bills />)}
      />
      <Route
        path="/associations/:associationId/bank"
        element={signedInPage(<Bank />)}
      />
      <Route
        path="/associations/:associationId/close"
        element={signedInPage(<CloseDesk />)}
      />
      <Route
        path="/associations/:associationId/owners"
        element={signedInPage(<Owners />)}
      />
      <Route
        path="/associations/:associationId/statements"
        element={signedInPage(<Statements />)}
      />
      <Route
        path="/associations/:associationId/board-packets"
        element={signedInPage(<BoardPackets />)}
      />
      {/* Before the route of a packet: "reports" is no packet's id. */}
      <Route
        path="/associations/:associationId/board-packets/reports"
        element={signedInPage(<BoardReports />)}
      />
      <Route
        path="/associations/:associationId/board-packets/:packetId"
        element={signedInPage(<BoardPacket />)}
      />
      {/* The reserve plans of an association, and one of them open
          (docs/specs/f1-reserve-fund-planner.md). */}
      <Route
        path="/associations/:associationId/reserve-plan"
        element={signedInPage(<ReservePlan />)}
      />
      <Route
        path="/associations/:associationId/reserve-plan/:planId"
        element={signedInPage(<ReservePlan />)}
      />
      <Route
        path="/associations/:associationId/documents"
        element={signedInPage(<Documents />)}
      />
      <Route
        path="/associations/:associationId/documents/:documentId"
        element={signedInPage(<Documents />)}
      />
      {/* What the documents say of an association's rules
          (docs/specs/m5-1-association-onboarding.md). */}
      <Route
        path="/associations/:associationId/rule-sheet"
        element={signedInPage(<RuleSheet />)}
      />
      {/* The six addresses of the inspections, all drawn by one page,
          which reads the view from its address
          (docs/specs/m4-7-1-inspections.md). */}
      <Route
        path="/associations/:associationId/inspections"
        element={signedInPage(<Inspections />)}
      />
      <Route
        path="/associations/:associationId/inspections/rounds/:roundId"
        element={signedInPage(<Inspections />)}
      />
      <Route
        path="/associations/:associationId/inspections/violations"
        element={signedInPage(<Inspections />)}
      />
      <Route
        path="/associations/:associationId/inspections/violations/:violationId"
        element={signedInPage(<Inspections />)}
      />
      <Route
        path="/associations/:associationId/inspections/violations/:violationId/notices/:number"
        element={signedInPage(<Inspections />)}
      />
      <Route
        path="/associations/:associationId/inspections/rules"
        element={signedInPage(<Inspections />)}
      />
      <Route path="/audit" element={signedInPage(<AuditLog />)} />
      <Route path="/invoices" element={signedInPage(<InvoiceInbox />)} />
      {/* The invoices vendors sent, the inbox's second tab, and one of them
          open beside the list
          (docs/specs/m3-6-a-vendor-sends-an-invoice.md). Before the route
          of an email: "from-vendors" is no email's id. */}
      <Route
        path="/invoices/from-vendors"
        element={signedInPage(<VendorSubmissions />)}
      />
      <Route
        path="/invoices/from-vendors/:submissionId"
        element={signedInPage(<VendorSubmissions />)}
      />
      <Route
        path="/invoices/:emailId"
        element={signedInPage(<InvoiceInbox />)}
      />
      <Route
        path="/questionnaires"
        element={signedInPage(<Questionnaires />)}
      />
      <Route
        path="/questionnaires/:questionnaireId"
        element={signedInPage(<Questionnaires />)}
      />
      {/* The owners' emails, and one of them open beside the list
          (docs/specs/m4-2-1-owner-emails.md). */}
      <Route path="/owner-emails" element={signedInPage(<OwnerEmails />)} />
      <Route
        path="/owner-emails/:emailId"
        element={signedInPage(<OwnerEmails />)}
      />
      {/* The questions owners asked in the portal, and one of them open beside
          the list (docs/specs/m4-3-homeowner-assistant.md). */}
      <Route
        path="/owner-questions"
        element={signedInPage(<OwnerQuestions />)}
      />
      <Route
        path="/owner-questions/:questionId"
        element={signedInPage(<OwnerQuestions />)}
      />
      {/* What owners asked to change about their homes, and one of them open
          beside the list (docs/specs/m2-3-architectural-requests.md). */}
      <Route
        path="/architectural-requests"
        element={signedInPage(<ArchitecturalRequests />)}
      />
      <Route
        path="/architectural-requests/:requestId"
        element={signedInPage(<ArchitecturalRequests />)}
      />
      <Route path="/vendors" element={signedInPage(<Vendors />)} />
      <Route path="/vendors/:vendorId" element={signedInPage(<Vendor />)} />
      <Route path="/" element={<Navigate to="/associations" replace />} />
      <Route path="/today" element={signedInPage(<Today />)} />
      <Route path="/work" element={signedInPage(<Work />)} />
      <Route path="/agents" element={signedInPage(<AgentRuns />)} />
      {/* Before the route of a run: "record" is no run's id
          (docs/specs/a1-agent-track-record.md). */}
      <Route path="/agents/record" element={signedInPage(<TrackRecord />)} />
      <Route path="/agents/:runId" element={signedInPage(<AgentRuns />)} />
      <Route path="/staff" element={signedInPage(<Staff />)} />
    </Routes>
  );
}
