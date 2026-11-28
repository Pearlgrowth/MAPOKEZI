import { useParams } from "react-router-dom";

// TODO(pearl): raw message, parsed fields with low-confidence highlights (editable),
//   SlotPicker, Confirm (staff action) and Decline. See README 7.3 mock-up.
export default function RequestDetail() {
  const { id } = useParams();
  return <h1 className="text-2xl font-semibold">Request #{id} - TODO(pearl)</h1>;
}
