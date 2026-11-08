// Inputs have two decimal places. Integer arithmetic matches backend HALF_UP rounding.
export function serviceNet(hours, rate) {
  const cents = (value) => {
    if (!/^\d+(\.\d{1,2})?$/.test(String(value))) return null;
    const [whole, fraction = ""] = String(value).split(".");
    return BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
  };
  const quantity = cents(hours),
    price = cents(rate);
  if (quantity === null || price === null || quantity <= 0n || price <= 0n)
    return "";
  const net = (quantity * price + 50n) / 100n;
  return `${net / 100n}.${String(net % 100n).padStart(2, "0")}`;
}
