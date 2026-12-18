/// Locale-independent date/time formatting for the Super Admin module.
String formatDateTime(DateTime? value) {
  if (value == null) return '—';
  final local = value.toLocal();
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  final hour = local.hour == 0
      ? 12
      : (local.hour > 12 ? local.hour - 12 : local.hour);
  final minute = local.minute.toString().padLeft(2, '0');
  final period = local.hour >= 12 ? 'PM' : 'AM';
  return '${months[local.month - 1]} ${local.day}, ${local.year} '
      '$hour:$minute $period';
}

String formatDate(DateTime? value) {
  if (value == null) return 'Any date';
  final local = value.toLocal();
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  return '${months[local.month - 1]} ${local.day}, ${local.year}';
}

String shortId(String? value, {int length = 8}) {
  if (value == null || value.isEmpty) return '—';
  return value.length <= length ? value : value.substring(0, length);
}
