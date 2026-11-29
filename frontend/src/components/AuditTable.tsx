import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export default function AuditTable() {
  const { data = [], error, isLoading } = useQuery({ queryKey: ["audit"], queryFn: api.audit });
  if (isLoading) return <p>Loading audit entries…</p>;
  if (error) return <p role="alert">{String(error)}</p>;
  return <div className="overflow-x-auto rounded border bg-white"><table className="w-full text-left text-sm"><thead><tr className="border-b bg-slate-100"><th className="p-3">Time</th><th className="p-3">Staff</th><th className="p-3">Action</th><th className="p-3">Entity</th><th className="p-3">Details</th></tr></thead><tbody>{data.map((row) => <tr key={row.id} className="border-b"><td className="p-3">{new Date(row.at).toLocaleString()}</td><td className="p-3">{row.staff || "System"}</td><td className="p-3">{row.action}</td><td className="p-3">{row.entity} #{row.entity_id}</td><td className="max-w-lg truncate p-3">{JSON.stringify(row.details)}</td></tr>)}</tbody></table></div>;
}
