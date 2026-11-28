import { memo, useEffect, useState } from 'react';
import PropTypes from 'prop-types';
import { useTranslation } from 'react-i18next';
import { computeDisplayTimer } from '../game/clockUtils';
import { formatClockTime, readTimerSeconds } from '../utils';
import { playerDisplayForColor } from '../utils/playerDisplay';
import PlayerNick from './PlayerNick';
import { PieceCountRow } from './PieceCounts';

function PlayerBar({
  color,
  position,
  playersInfo,
  timer,
  timerSyncedAt,
  moversColor,
  myColor,
  timeControl,
  countsByType,
  showRating = false,
  gameOver = false,
  waiting = false,
}) {
  const { t } = useTranslation();
  const hasTimer = Boolean(timeControl && timer);
  const isActive = hasTimer && moversColor === color;
  // Визуальный маркер «сейчас ходит этот игрок» — без привязки к таймеру:
  // в партиях без контроля времени иначе не видно, чей ход.
  const isTurn = !gameOver && !waiting && moversColor === color;
  const isSelf = myColor === color;

  const [seconds, setSeconds] = useState(() => (
    hasTimer
      ? readTimerSeconds(
        computeDisplayTimer({
          timer,
          timerSyncedAt,
          moversColor,
          timeControl,
          gameOver,
          waiting,
        }),
        color,
      )
      : null
  ));

  useEffect(() => {
    const compute = () => readTimerSeconds(
      computeDisplayTimer({
        timer,
        timerSyncedAt,
        moversColor,
        timeControl,
        gameOver,
        waiting,
      }),
      color,
    );

    setSeconds(compute());
    if (!hasTimer || gameOver || waiting || !isActive) {
      return undefined;
    }

    const id = setInterval(() => setSeconds(compute()), 100);
    return () => clearInterval(id);
  }, [timer, timerSyncedAt, moversColor, timeControl, gameOver, waiting, color, hasTimer, isActive]);

  const low = hasTimer && seconds != null && seconds <= 10;
  const { nickname, title, rating, ratingDelta } = playerDisplayForColor(
    playersInfo,
    color,
    t,
    gameOver,
  );

  return (
    <div
      className={[
        'game-player-bar',
        'game-player-bar--mobile',
        `game-player-bar--${position}`,
        isSelf ? 'game-player-bar--self' : 'game-player-bar--opponent',
        isTurn ? 'game-player-bar--turn' : '',
      ].filter(Boolean).join(' ')}
    >
      <div className="game-player-bar__info">
        <PlayerNick
          className={['game-player-bar__nick', isSelf ? 'game-player-bar__nick--self' : ''].filter(Boolean).join(' ')}
          nickname={nickname}
          title={title}
          rating={rating}
          ratingDelta={ratingDelta}
          showRating={showRating}
          showRatingDelta={showRating && gameOver}
        />
        <PieceCountRow color={color} countsByType={countsByType} />
      </div>
      {hasTimer && (
        <span
          className={[
            'game-player-bar__time',
            isActive ? 'game-player-bar__time--active' : '',
            low ? 'game-player-bar__time--low' : '',
          ].filter(Boolean).join(' ')}
          aria-label={t('game.time')}
        >
          {formatClockTime(seconds)}
        </span>
      )}
    </div>
  );
}

export default memo(PlayerBar);

PlayerBar.propTypes = {
  color: PropTypes.string.isRequired,
  position: PropTypes.oneOf(['top', 'bottom']).isRequired,
  playersInfo: PropTypes.arrayOf(PropTypes.object),
  timer: PropTypes.object,
  timerSyncedAt: PropTypes.number,
  moversColor: PropTypes.string,
  myColor: PropTypes.string,
  timeControl: PropTypes.number,
  countsByType: PropTypes.object,
  showRating: PropTypes.bool,
  gameOver: PropTypes.bool,
  waiting: PropTypes.bool,
};
