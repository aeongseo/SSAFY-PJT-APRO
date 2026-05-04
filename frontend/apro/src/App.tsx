import { useState } from 'react'
import './App.css'

function App() {
  const [count, setCount] = useState(0)

  return (
    <>
      <h1>apro-frontend 초기 세팅 완료</h1>
      <p>Task 211 - FE 초기 세팅 진행 중</p>
      <button onClick={() => setCount((count) => count + 1)}>
        count is {count}
      </button>
    </>
  )
}

export default App