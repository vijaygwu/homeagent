// Whether this copy takes a document from a person
// (docs/specs/m5-1-association-onboarding.md): a hosted copy does not. The
// page that holds the form asks it, and so does every page that leads there.
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

/** The copy's setting, asked through an association; null where there is no
 * such association. It is asked only once an association is given. */
export function useDocumentEntry(associationId: string | undefined) {
  return useQuery({
    queryKey: ["document-entry", associationId],
    enabled: associationId !== undefined,
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/document-entry",
        { params: { path: { association_id: associationId ?? "" } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // No such association: the page says so itself.
        return null;
      }
      throw new Error(`GET document-entry answered ${response.status}`);
    },
  });
}
