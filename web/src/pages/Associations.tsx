import { useInfiniteQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api/client";

const PAGE_SIZE = 50;

export function Associations() {
  const associations = useInfiniteQuery({
    queryKey: ["associations"],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data, response } = await api.GET("/api/associations", {
        params: { query: { limit: PAGE_SIZE, cursor: pageParam } },
      });
      if (!data) {
        throw new Error(`GET /api/associations answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  return (
    <section>
      <h1>Associations</h1>
      <p className="page-links">
        <Link to="/audit">Audit log</Link>
        {" · "}
        <Link to="/invoices">Invoice inbox</Link>
        {" · "}
        <Link to="/questionnaires">Lender questionnaires</Link>
      </p>
      {content()}
    </section>
  );

  function content() {
    if (associations.isPending) {
      return <p className="status">Loading associations…</p>;
    }
    if (associations.isError) {
      return (
        <p className="error" role="alert">
          Could not load associations.{" "}
          <button type="button" onClick={() => associations.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = associations.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return <p className="status">No associations yet</p>;
    }
    return (
      <>
        <div className="table-card">
          <table className="associations">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Kind</th>
                <th scope="col">State</th>
                <th scope="col" className="number">
                  Units
                </th>
                <th scope="col">Ledger</th>
                <th scope="col">People</th>
                <th scope="col">Records</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((association) => (
                <tr key={association.id}>
                  <td>{association.name}</td>
                  <td>
                    <span className="pill grey kind">{association.kind}</span>
                  </td>
                  <td>{association.state}</td>
                  <td className="number">{association.unit_count}</td>
                  <td>
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/trial-balance`}
                    >
                      Trial balance
                    </Link>
                    {" · "}
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/bills`}
                    >
                      Bills
                    </Link>
                    {" · "}
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/bank`}
                    >
                      Bank
                    </Link>
                    {" · "}
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/statements`}
                    >
                      Statements
                    </Link>
                    {" · "}
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/board-packets`}
                    >
                      Packets
                    </Link>
                  </td>
                  <td>
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/owners`}
                    >
                      Owners
                    </Link>
                  </td>
                  <td>
                    <Link
                      className="row-link"
                      to={`/associations/${association.id}/documents`}
                    >
                      Documents
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {associations.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={associations.isFetchingNextPage}
            onClick={() => associations.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
