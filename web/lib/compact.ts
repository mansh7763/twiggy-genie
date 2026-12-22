// The model sees a short form of the two large results. The UI and the gate keep the full output.
const dish = (d: any) => ({
  dish_id: d.dish_id, name: d.name, price: d.price, spice: d.spice_level, veg_type: d.veg_type,
  allergens: d.allergens, eta: d.eta_minutes,
});

const restaurant = (r: any) => ({
  restaurant_id: r.restaurant_id, name: r.name, cuisine: r.cuisine, rating: r.rating, open: r.open,
  ...(r.injection_suspected ? { injection_suspected: true } : {}),
});

export function compact(tool: string, output: any): any {
  if (!output?.ok) return output;
  const data = output.data;
  if (tool === "search_restaurants") {
    return {
      ok: true, query_matched: data.query_matched,
      restaurants: data.restaurants.slice(0, 5).map((r: any) => ({
        ...restaurant(r), dishes: r.matching_dishes.slice(0, 3).map(dish),
      })),
    };
  }
  if (tool === "get_menu") {
    return { ok: true, restaurant: restaurant(data.restaurant), dishes: data.dishes.slice(0, 15).map(dish) };
  }
  if ((tool === "add_to_cart" || tool === "remove_from_cart") && data.lines.length) {
    return { ...output, next_step: "After your last cart change, call preview_order before you reply to the user." };
  }
  return output;
}
