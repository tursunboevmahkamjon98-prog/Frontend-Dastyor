import type { MaterialType } from "@/lib/api";
import Art3D from "@/components/Art3D";

/** Material type as its 3D picture, the same everywhere in the cabinet. */
export default function TypeIcon({ type, small = false }: { type: MaterialType; small?: boolean }) {
  return <Art3D name={type} size={small ? 34 : 48} />;
}
