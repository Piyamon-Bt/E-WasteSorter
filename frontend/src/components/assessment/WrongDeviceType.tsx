import { TriangleAlert } from 'lucide-react'
import { useAssessment } from '../../state/AssessmentContext'
import { useNavigation } from '../../state/Navigation'
import type { DeviceType } from '../../types/api'
import { Button } from '../ui/Button'

const kind: Record<DeviceType, string> = { mobile: 'phone', laptop: 'laptop' }

/**
 * Stops the assessment when the device is not the type chosen in step 1.
 * The type sets the photo views, the checks and the pricing rules, so carrying on gives a wrong result.
 */
export function WrongDeviceType({ chosen, actual, from }: { chosen: DeviceType; actual: DeviceType; from: 'photos' | 'model' }) {
  const { actions } = useAssessment()
  const { goToSection } = useNavigation()
  return (
    <div role="alert" className="rounded-lg border-2 border-danger bg-danger-soft px-4 py-4 text-ink sm:px-5">
      <p className="flex items-start gap-2 text-[17px] font-semibold text-danger">
        <TriangleAlert aria-hidden className="mt-[3px] size-5 shrink-0" />
        Wrong device type: this is a {kind[actual]}, but you chose {kind[chosen]}.
      </p>
      <p className="mt-2 text-[15px]">
        {from === 'photos' ? 'The photos show' : 'The model you entered is'} a {kind[actual]}. The device type decides which photos, checks and
        price rules are used, so you cannot continue with the wrong one.
      </p>
      <p className="mt-1 text-[15px]">Changing the type clears your photos and answers, and you start again from step 1.</p>
      <Button
        className="mt-3"
        onClick={() => {
          actions.setDevice(actual)
          goToSection('device')
        }}
      >
        Change to {kind[actual]} and start again
      </Button>
    </div>
  )
}
