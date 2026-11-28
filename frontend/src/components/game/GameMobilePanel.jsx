import { useTranslation } from 'react-i18next';
import GameChat from '../GameChat';
import { COLOR_WHITE } from '../../constants';

export default function GameMobilePanel({
  state,
  modeAi,
  modeHotseat = false,
  wsReconnecting,
  message,
  messageType,
  onSendChat,
  chatHidden,
  onToggleChatHidden,
  roomId,
}) {
  const { t } = useTranslation();

  if (modeAi || modeHotseat) {
    // Постоянная полоса «чей ход»: на телефоне без неё не видно,
    // кто должен ходить (особенно в хотсите, где экран у двоих общий).
    const turnStrip = !state.waiting && !state.gameOver && state.moversColor
      ? (
        <div
          className={[
            'mobile-turn-strip',
            state.moversColor === COLOR_WHITE
              ? 'mobile-turn-strip--white'
              : 'mobile-turn-strip--black',
          ].join(' ')}
        >
          {t('server.nowTurn', { color: state.moversColor })}
        </div>
      )
      : null;
    return (
      <div className="game-mobile-panel">
        {message && <div className={`message message-${messageType}`}>{message}</div>}
        {turnStrip}
      </div>
    );
  }

  return (
    <div className="game-mobile-panel">
      {message && (
        <div className={`message message-${messageType}`}>{message}</div>
      )}
      <aside className="room-left" aria-label={t('game.chatAria')}>
        <GameChat
          messages={state.chatMessages}
          onSend={onSendChat}
          disabled={wsReconnecting || state.opponentDisconnected}
          chatHidden={chatHidden}
          onToggleHidden={onToggleChatHidden}
          roomId={roomId}
        />
      </aside>
    </div>
  );
}
