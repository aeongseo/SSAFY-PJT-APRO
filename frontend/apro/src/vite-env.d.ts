/// <reference types="vite/client" />

declare module '*.svg' {
  import * as React from 'react'
  const ReactComponent: React.FunctionComponent<React.SVGProps<SVGSVGElement>>
  export default ReactComponent
}

declare module '*.png' {
  const src: string
  export default src
}

declare module '*.css' {
  const css: { [key: string]: string }
  export default css
}