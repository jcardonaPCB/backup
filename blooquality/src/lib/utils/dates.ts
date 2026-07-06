export function formatRemainingTime(targetDate: Date): string {
  const now = new Date();

  const diffMs = targetDate.getTime() - now.getTime();

  if (diffMs <= 0) {
    return "Expirado";
  }

  const totalMinutes = Math.floor(diffMs / 1000 / 60);

  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;

  return `${hours}h ${minutes} min restantes`;
}