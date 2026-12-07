import { useNavigation } from '../../state/Navigation'

export function Wordmark() {
  const { goToSection } = useNavigation()
  return (
    <a
      href="#device"
      onClick={(e) => {
        e.preventDefault()
        goToSection('device')
      }}
      className="inline-flex min-h-11 items-center"
      aria-label="ReSpark — go to the start"
    >
      <img src="/assets/images/respark-wordmark.svg" alt="" className="h-[22px] w-auto" />
    </a>
  )
}
