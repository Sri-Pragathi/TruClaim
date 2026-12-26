export type SkeletonVariant = "text" | "card" | "circle" | "rect";

export interface SkeletonProps {
  variant?: SkeletonVariant;
  className?: string;
}

const VARIANT_CLASSES: Record<SkeletonVariant, string> = {
  text: "h-4 w-full rounded-md",
  card: "h-28 w-full rounded-xl",
  circle: "h-10 w-10 rounded-full",
  rect: "h-16 w-full rounded-lg"
};

export function Skeleton({ variant = "text", className = "" }: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse bg-navy-100 motion-reduce:animate-none ${VARIANT_CLASSES[variant]} ${className}`}
    />
  );
}
