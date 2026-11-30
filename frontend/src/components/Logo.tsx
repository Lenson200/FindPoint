import Image from "next/image";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <span className={`logo ${compact ? "logo--compact" : ""}`}>
      <Image src="/logo-horizontal.png" alt="Find Point Trading and Services" width={compact ? 58 : 180} height={compact ? 40 : 124} priority />
    </span>
  );
}
