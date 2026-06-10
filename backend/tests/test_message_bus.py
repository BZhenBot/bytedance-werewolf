import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.communication.message_bus import MessageBus, Message, MessageType


class TestMessageBus(unittest.TestCase):
    
    def setUp(self):
        self.message_bus = MessageBus()
    
    def test_subscribe_and_unsubscribe(self):
        def callback(msg):
            pass
        
        self.message_bus.subscribe("p1", callback)
        self.assertIn("p1", self.message_bus.subscribers)
        
        self.message_bus.unsubscribe("p1")
        self.assertNotIn("p1", self.message_bus.subscribers)
    
    def test_send_message_to_target(self):
        received = []
        def callback(msg):
            received.append(msg)
        
        self.message_bus.subscribe("p1", callback)
        self.message_bus.subscribe("p2", callback)
        
        message = Message(
            message_id="test1",
            sender_id="system",
            content="Hello",
            message_type=MessageType.PRIVATE_MESSAGE,
            target_ids=["p1"]
        )
        
        self.message_bus.send_message(message)
        
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].content, "Hello")
    
    def test_broadcast_public_speech(self):
        received = []
        def callback(msg):
            received.append(msg)
        
        self.message_bus.subscribe("p1", callback)
        self.message_bus.subscribe("p2", callback)
        
        self.message_bus.broadcast_public_speech("game1", "p1", "Test speech")
        
        self.assertEqual(len(received), 2)
        self.assertEqual(received[0].message_type, MessageType.PUBLIC_SPEECH)
        self.assertEqual(received[0].content, "Test speech")
    
    def test_broadcast_game_start(self):
        received = []
        def callback(msg):
            received.append(msg)
        
        self.message_bus.subscribe("p1", callback)
        
        role_assignments = {"p1": "seer", "p2": "werewolf"}
        self.message_bus.broadcast_game_start("game1", role_assignments)
        
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].message_type, MessageType.GAME_START)
    
    def test_send_private_message(self):
        received_p1 = []
        received_p2 = []
        
        def callback_p1(msg):
            received_p1.append(msg)
        
        def callback_p2(msg):
            received_p2.append(msg)
        
        self.message_bus.subscribe("p1", callback_p1)
        self.message_bus.subscribe("p2", callback_p2)
        
        self.message_bus.send_private_message("game1", "p1", "p2", "Secret message")
        
        self.assertEqual(len(received_p1), 0)
        self.assertEqual(len(received_p2), 1)
        self.assertEqual(received_p2[0].content, "Secret message")
    
    def test_filter_rules(self):
        received = []
        def callback(msg):
            received.append(msg)
        
        self.message_bus.subscribe("p1", callback)
        
        def filter_rule(player_id, message):
            return message.message_type != MessageType.PRIVATE_MESSAGE
        
        self.message_bus.add_filter_rule(filter_rule)
        
        public_msg = Message(
            message_id="test1",
            sender_id="system",
            content="Public",
            message_type=MessageType.PUBLIC_SPEECH
        )
        
        private_msg = Message(
            message_id="test2",
            sender_id="system",
            content="Private",
            message_type=MessageType.PRIVATE_MESSAGE
        )
        
        self.message_bus.send_message(public_msg)
        self.message_bus.send_message(private_msg)
        
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].content, "Public")
    
    def test_get_player_messages(self):
        self.message_bus.subscribe("p1", lambda msg: None)
        self.message_bus.subscribe("p2", lambda msg: None)
        
        self.message_bus.broadcast_public_speech("game1", "p2", "Hello everyone")
        self.message_bus.send_private_message("game1", "p2", "p1", "Secret to p1")
        
        p1_messages = self.message_bus.get_player_messages("p1")
        self.assertEqual(len(p1_messages), 2)
        
        p2_messages = self.message_bus.get_player_messages("p2")
        self.assertEqual(len(p2_messages), 1)
    
    def test_get_public_messages(self):
        self.message_bus.subscribe("p1", lambda msg: None)
        
        self.message_bus.broadcast_public_speech("game1", "p1", "Public speech")
        self.message_bus.send_private_message("game1", "p1", "p2", "Private")
        self.message_bus.broadcast_game_start("game1", {"p1": "seer"})
        
        public = self.message_bus.get_public_messages()
        self.assertEqual(len(public), 2)
    
    def test_clear_history(self):
        self.message_bus.subscribe("p1", lambda msg: None)
        self.message_bus.broadcast_public_speech("game1", "p1", "Test")
        
        self.assertEqual(len(self.message_bus.message_history), 1)
        
        self.message_bus.clear_history()
        self.assertEqual(len(self.message_bus.message_history), 0)


if __name__ == '__main__':
    unittest.main()