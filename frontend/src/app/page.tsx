import { InvesitApp } from "@/components/InvesitApp";
import { API_URL } from "@/lib/config";

export default function Home() {
  return <InvesitApp apiUrl={API_URL} />;
}
