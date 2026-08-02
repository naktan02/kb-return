"use client";

import {
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
  useCallback,
  useRef,
  useState,
} from "react";

/**
 * 가로 스크롤 영역을 PC에서도 손으로 미는 것처럼 움직이게 한다.
 * 터치 기기는 브라우저의 기본 관성 스크롤을 유지하고, 마우스 드래그가 실제로
 * 발생한 경우에만 뒤따르는 버튼 클릭을 취소한다.
 */
export function useHorizontalDragScroll<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const drag = useRef({ pointerId: -1, startX: 0, startScrollLeft: 0 });
  const moved = useRef(false);
  const [isDragging, setIsDragging] = useState(false);

  const onPointerDown = useCallback((event: ReactPointerEvent<T>) => {
    if (event.pointerType !== "mouse" || event.button !== 0) return;
    drag.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startScrollLeft: event.currentTarget.scrollLeft,
    };
    moved.current = false;
    event.currentTarget.setPointerCapture(event.pointerId);
  }, []);

  const onPointerMove = useCallback((event: ReactPointerEvent<T>) => {
    if (drag.current.pointerId !== event.pointerId) return;
    const distance = event.clientX - drag.current.startX;
    if (!moved.current && Math.abs(distance) < 5) return;
    moved.current = true;
    setIsDragging(true);
    event.preventDefault();
    event.currentTarget.scrollLeft = drag.current.startScrollLeft - distance;
  }, []);

  const finishDrag = useCallback((event: ReactPointerEvent<T>) => {
    if (drag.current.pointerId !== event.pointerId) return;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    drag.current.pointerId = -1;
    setIsDragging(false);
  }, []);

  const onClickCapture = useCallback((event: ReactMouseEvent<T>) => {
    if (!moved.current) return;
    event.preventDefault();
    event.stopPropagation();
  }, []);

  return {
    ref,
    isDragging,
    dragHandlers: {
      onPointerDown,
      onPointerMove,
      onPointerUp: finishDrag,
      onPointerCancel: finishDrag,
      onClickCapture,
    },
  };
}
