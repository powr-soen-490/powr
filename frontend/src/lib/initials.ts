// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Letters for an avatar: "Mykonos Grill" -> "MG", "john@example.com" -> "J".
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  return words
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('')
}
