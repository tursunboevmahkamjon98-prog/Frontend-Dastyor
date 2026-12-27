import Image from "next/image";
import type { MaterialType } from "@/lib/api";

export type Art = MaterialType | "step1" | "step2" | "step3"
  | "uy" | "papka" | "profil" | "samolyot" | "globus" | "qulf" | "hamyon" | "sovga" | "kutubxona";

/** One of the Rahnamo 3D pictures (public/art3d); decorative, the text beside it carries the meaning. */
export default function Art3D({ name, size, className = "", priority }: {
  name: Art;
  size: number;
  className?: string;
  priority?: boolean;
}) {
  return (
    <Image
      src={`/art3d/${name}.webp`}
      alt=""
      width={size}
      height={size}
      priority={priority}
      unoptimized
      draggable={false}
      className={`pointer-events-none shrink-0 select-none object-contain ${className}`}
    />
  );
}
