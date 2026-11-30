export function steps(n: number): number {
  if (n <= 0 || !Number.isInteger(n)) {
    throw new Error('Only positive integers are allowed')
  }

  return calculateStepsRecursively(n, 0)
}

function calculateStepsRecursively(
  currentNumber: number,
  stepCount: number,
): number {
  // stepCount tracks how many transitions have already happened.
  if (currentNumber === 1) {
    return stepCount
  }

  const nextNumber =
    currentNumber % 2 === 0
      ? currentNumber / 2
      : currentNumber * 3 + 1

  return calculateStepsRecursively(nextNumber, stepCount + 1)
}
