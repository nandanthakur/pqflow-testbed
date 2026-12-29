SELECT id AS message_id, ticket_id, author, text, CAST(sent_at AS TIMESTAMP) AS sent_at
FROM support_messages
