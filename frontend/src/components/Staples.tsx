import type { PastMeal } from '../lib/api'

/**
 * Everyday Indian staples, logged in one tap without using an AI scan.
 * Typical home-style values per portion (approximate; see scripts/eval_indian_food.py).
 */
export const STAPLES: PastMeal[] = [
  { name: 'Chai (1 cup)', emoji: '☕', calories: 90, protein: 2, carbs: 13, fat: 3, fiber: 0 },
  { name: 'Roti (1)', emoji: '🫓', calories: 100, protein: 3, carbs: 18, fat: 2, fiber: 2 },
  { name: 'Dal (1 katori)', emoji: '🍲', calories: 150, protein: 8, carbs: 20, fat: 4, fiber: 4 },
  { name: 'Rice (1 katori)', emoji: '🍚', calories: 195, protein: 4, carbs: 43, fat: 0, fiber: 1 },
  { name: 'Dahi (1 katori)', emoji: '🥛', calories: 90, protein: 5, carbs: 7, fat: 5, fiber: 0 },
  { name: 'Boiled egg (1)', emoji: '🥚', calories: 78, protein: 6, carbs: 1, fat: 5, fiber: 0 },
  { name: 'Banana (1)', emoji: '🍌', calories: 105, protein: 1, carbs: 27, fat: 0, fiber: 3 },
]

export function Staples({ onPick }: { onPick: (m: PastMeal) => void }) {
  return (
    <section className="staples" aria-labelledby="staples-title">
      <h2 className="field-label" id="staples-title">Everyday staples · one tap, no scan</h2>
      <ul className="staple-list">
        {STAPLES.map((m) => (
          <li key={m.name}>
            <button type="button" className="staple" onClick={() => onPick(m)} aria-label={`Add ${m.name}, ${m.calories} kcal`}>
              <span aria-hidden>{m.emoji}</span> {m.name} <span className="staple-kcal num" aria-hidden>{m.calories}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
