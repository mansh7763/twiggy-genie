const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS = ["veg", "jain", "eggetarian", "nonveg"];

export function ProfileFields({ values = {} }: { values?: Record<string, any> }) {
  return (
    <>
      <label>Diet
        <select name="diet" defaultValue={values.diet ?? "veg"}>{DIETS.map((d) => <option key={d}>{d}</option>)}</select>
      </label>
      <label>City
        <select name="city" defaultValue={values.city ?? "Bengaluru"}>{CITIES.map((c) => <option key={c}>{c}</option>)}</select>
      </label>
      <label>Delivery address<input name="address" defaultValue={values.address ?? ""} /></label>
      <label>Allergens, separated by commas
        <input name="allergens" placeholder="peanut, dairy" defaultValue={(values.allergens ?? []).join(", ")} />
      </label>
      <label>Default budget (₹)<input name="budget" type="number" min="1" defaultValue={values.budget ?? 500} /></label>
    </>
  );
}
