"use client";

import { useEffect, useState } from "react";

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

export default function TrackingCard({ orderId }: { orderId: string }) {
  const [order, setOrder] = useState<any>(null);
  useEffect(() => {
    const source = new EventSource(`/api/track/${orderId}`);
    source.onmessage = (event) => {
      const next = JSON.parse(event.data);
      setOrder(next);
      if (next.status === "DELIVERED" || next.status === "CANCELLED") source.close();
    };
    return () => source.close();
  }, [orderId]);

  if (!order) return null;
  const at = STEPS.indexOf(order.status);
  return (
    <div className="tracking" aria-live="polite">
      <b>{order.status === "CANCELLED" ? "Order cancelled" : order.status === "DELIVERED" ? "Delivered"
        : `About ${order.minutes_remaining} min to go`}</b>
      <ol>{STEPS.map((step, i) => <li key={step} className={i <= at ? "done" : ""}>{step.replaceAll("_", " ").toLowerCase()}</li>)}</ol>
    </div>
  );
}
