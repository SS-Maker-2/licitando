-- 1. Tabla de perfiles con roles
create table if not exists public.profiles (
  id uuid references auth.users(id) on delete cascade primary key,
  email text not null,
  nombre text,
  rol text not null default 'readonly' check (rol in ('admin', 'operaciones', 'readonly')),
  activo boolean not null default true,
  created_at timestamptz default now()
);

-- 2. RLS: solo el backend (service_role) puede leer/escribir
alter table public.profiles enable row level security;

create policy "service_role full access" on public.profiles
  using (true)
  with check (true);

-- 3. Trigger: crea perfil automáticamente al crear usuario en Auth
create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, email, nombre, rol)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data->>'nombre', new.email),
    coalesce(new.raw_user_meta_data->>'rol', 'readonly')
  );
  return new;
end;
$$ language plpgsql security definer;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();
