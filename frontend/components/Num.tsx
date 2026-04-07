"use client";
import { useRef, useEffect } from "react";
import clsx from "clsx";

interface Props {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  sign?: boolean;
  className?: string;
  colorize?: boolean;  // green if positive, red if negative
}

export default function Num({
  value,
  decimals = 2,
  prefix = "",
  suffix = "",
  sign = false,
  className,
  colorize = false,
}: Props) {
  const ref = useRef<HTMLSpanElement>(null);
  const prev = useRef(value);

  useEffect(() => {
    if (prev.current !== value && ref.current) {
      ref.current.classList.remove("num-animate");
      void ref.current.offsetWidth; // reflow
      ref.current.classList.add("num-animate");
    }
    prev.current = value;
  }, [value]);

  const formatted = value.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

  const signStr = sign && value > 0 ? "+" : "";

  const colorClass = colorize
    ? value > 0
      ? "text-[#00FF85]"
      : value < 0
      ? "text-[#FF3B5C]"
      : "text-[#888]"
    : "";

  return (
    <span ref={ref} className={clsx("font-mono", colorClass, className)}>
      {prefix}{signStr}{formatted}{suffix}
    </span>
  );
}
