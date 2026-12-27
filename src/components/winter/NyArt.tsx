/* A New Year 3D picture (public/art3d/ny), rendered in the same style as
 * the material pictures. Pure decoration, placed and sized by the caller. */
export type NyName = "archa" | "qoragay" | "holly" | "bant" | "qor" | "yulduz" | "shar-oltin" | "shar-kumush";

export default function NyArt({ name, className = "", style }: {
  name: NyName;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    // eslint-disable-next-line @next/next/no-img-element -- small, already sized and compressed
    <img src={`/art3d/ny/${name}.webp`} alt="" aria-hidden draggable={false} className={`pointer-events-none select-none ${className}`} style={style} />
  );
}
