$(function () {
  $('#show-password').on('change', function () { $('#id_password').attr('type', this.checked ? 'text' : 'password'); });
  $('.record-form').on('submit', function () { $(this).find('button[type="submit"]').prop('disabled', true).text('Saving…'); });
  $('select[name="status"]').on('change', function () { $(this).closest('form').trigger('submit'); });
});
