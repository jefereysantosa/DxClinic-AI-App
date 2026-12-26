enum Answer {
  yes('Ya'),
  no('Tidak'),
  unknown('Tidak tahu');

  const Answer(this.label);

  final String label;
}

class Question {
  const Question({required this.id, required this.orderNo, required this.text});

  factory Question.fromJson(Map<String, dynamic> json) => Question(
    id: json['question_id'] as String,
    orderNo: json['order_no'] as int,
    text: json['text'] as String,
  );

  final String id;
  final int orderNo;
  final String text;
}
