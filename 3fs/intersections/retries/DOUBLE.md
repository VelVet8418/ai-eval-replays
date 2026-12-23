# Three wider overlap windows with double edges

Take a square binary incidence matrix X with all row and column sums k. For each case below the permitted overlap between distinct rows is c through c+2, and k(k−1)=c(v−1)+2.

| v | k | c | Result | Complement width and bounds |
|---:|---:|---:|---|---|
| 23 | 10 | 4 | Feasible | 13, overlaps 7–9 |
| 29 | 6 | 1 | Impossible | 23, overlaps 18–20 |
| 31 | 14 | 6 | Impossible | 17, overlaps 9–11 |

The [binary witness](witness.txt) gives 23 rows in order. The [offline checker](double.py) verifies all sums and the full row Gram matrix, and repeats the check on the complement. Its excess graph has cycle lengths 2, 3, 6, 6, 6. The earlier [simple-cycle exclusions](../CYCLES.md) cover the case without double edges for both negative rows. This note proves the remaining exclusions. Complementation shifts every overlap by v−2k and is reversible.

Run in this directory with Python 3.10+ and assertions enabled.

~~~sh
python -I -B -S double.py
~~~

## A period test without assuming the column graph is simple

Put d=k−c. Write

    XXᵀ = dI + cJ + A,       XᵀX = dI + cJ + B.

A is symmetric, integral, nonnegative, has zero diagonal and has row sums two. It is a union of simple cycles and double edges. Regard a double edge as a cycle of length two. For a permutation P moving one step around each component, A=P+P⁻¹. Since d>2 and c≥0, XXᵀ is positive definite. Constant sums imply AX=XB. Thus B is symmetric, integral and similar to A. It has zero diagonal and row sums two. We do not assume its entries are nonnegative.

Define T₀=2I, T₁=A, Tₕ₊₁=ATₕ−Tₕ₋₁, and use the same polynomials on B. Then Tₕ(A)=Pʰ+P⁻ʰ. All eigenvalues of Tₕ(B) are in [−2,2]. The all-ones vector has eigenvalue 2.

Fix a column x=Xeⱼ. Write tₕ for entry jj of Tₕ(B) and Cₕ=xᵀPʰx. From XᵀTₕ(A)X=(dI+cJ+B)Tₕ(B), for h≥1,

    2Cₕ = d tₕ + 2c + tₕ₋₁ + tₕ₊₁.

Here t₀=2 and t₁=0. Since Cₕ is integral, induction makes every tₕ even. The value −2 would force eⱼ to be an eigenvector for −2, impossible because eⱼ has nonzero inner product with the all-ones vector. Hence tₕ is zero or two.

Equality tₕ=2 holds exactly when Tₕ(B)eⱼ=2eⱼ, by the spectral bound. By invertibility of X this is equivalent to Tₕ(A)x=2x, and hence to Pʰx=x, since the squared norm of x−Pʰx is 2xᵀx−xᵀTₕ(A)x. Therefore tₕ=2 exactly at multiples of the column's least positive period m. In particular m≥2.

Taking traces gives the same number of columns with period dividing h as rows on cycles of length dividing h. Subtracting smaller divisors successively for h=1,…,v gives exactly m times the number of m-cycles as the number of columns of period m. This accounts for all v columns even though an individual period was initially allowed to exceed v.

Substitution in the recurrence now fixes a column's circular correlations:

    C₀ = k
    Cₕ = c + [h=1] + [h=m−1]      for 1 ≤ h < m.

Both indicators contribute at h=1 when m=2. This is where a double edge differs from a simple cycle.

## Finite enumeration

For each multiset of lengths with at least one 2, the checker removes one 2 and enumerates every partition of v−2 into parts at least two. For every distinct length m, one period-m column must exist.

On a row cycle of length n this column repeats a segment of length g=gcd(m,n), since shifting by m fixes it. The checker enumerates all such binary segments up to a rotation that puts a one first, plus the all-zero segment. Weight and correlations add over cycles. If g<m, the segment contributes its entire weight at lag g, so the target there bounds that weight. Circular correlations at h and m−h agree. The search keeps all ways to meet the target through floor(m/2), sorting weights on equal cycles and rejecting negative residuals. This is a necessary test. It does not require realizing independent rotations simultaneously for all columns.

| v | Shapes containing 2 | Period test | Square determinant | Modular test | Weight test |
|---:|---:|---:|---:|---:|---:|
| 29 | 574 | 11 | 6 | 3 | 1 |
| 31 | 847 | 2 | 1 | 0 | 0 |

The checker constructs G=dI+cJ+A directly. Fraction-free elimination uses positive leading minors, and det G must equal (det X)².

### A finite-field obstruction

Work over the field of odd prime order p. Write r for the nullity of G modulo p. Split off a nonsingular summand by simultaneous row and column basis changes and denote the determinant of this summand by u up to a nonzero square. If the remaining diagonal vanishes but an off-diagonal entry is nonzero, adding one basis vector to the other produces a nonzero diagonal pivot. The checker uses this step and ordinary symmetric elimination.

Suppose the exponent of p in det G is exactly r and r is even. Then the rank s of X modulo p is at least v−r/2. Indeed, lifting elimination on X to integer row operations invertible modulo p makes v−s rows divisible by p, and the exponent in det X is r/2. Let W be the row space of X over this field with the ambient standard dot product. The rank of the form on W is v−r because the rows span W and have Gram matrix G. Its radical R has dimension s−(v−r). Since R lies in W perpendicular, this dimension is at most v−s. Consequently s=v−r/2 and dim R=r/2.

Lift a basis of the nonsingular part of W to split it orthogonally from the ambient space. This part has determinant u up to squares, since it realizes the nonsingular quotient of G. The remaining nondegenerate space has dimension r and contains the totally isotropic R of dimension r/2. Extending a basis of R in this space gives a matrix with blocks [0 F / Fᵀ H], of determinant (−1)^(r/2) det(F)². The ambient determinant is a square. Thus **(−1)^(r/2) u must be a square modulo p**.

The following failures use the indicated representatives from the checker. Superscripts in the shape count repeated lengths.

| Shape | p | r | u | Required square, reduced mod p |
|---|---:|---:|---:|---:|
| 2⁴ 3³ 6² | 7 | 8 | 6 | 6 |
| 2 3⁵ 4³ | 7 | 8 | 5 | 5 |
| 2 3³ 6³ | 7 | 6 | 1 | 6 |
| 2² 3 6⁴ | 5 | 6 | 3 | 2 |

### Weight on double edges

Let a be the number of double edges. Summing column weights restricted to their 2a rows must give 2ak. For each m, use all allowed period-m column patterns to list the possible weights on these rows. Add one independent choice per required column of period m, keeping every possible sum. The target fails for 2⁴ 3 9² and 2 3 4³ 6² at v=29. Only 2⁴ 3⁷ remains.

## Last case at 29

There are four double edges E, seven triangles T, eight columns of period two and 21 of period three. The checker verifies the following full list of weights, given up to reordering within each group of equal cycles.

| Column period | Weights on four double edges | Weights on seven triangles |
|---:|---|---|
| 2 | 0,1,1,1 | 0,0,0,0,0,0,3 |
| 3 | 0,0,0,0 | 0,0,0,1,1,2,2 |
| 3 | 0,0,0,2 | 0,0,0,1,1,1,1 |

Fix E and T. The six cross pairs of rows have total overlap six, since every cross pair has overlap one. Each period-two column meeting both contributes three. Each period-three column meeting both contributes two. Thus 3a+2b=6, where a and b count the two kinds meeting both. In particular a is even.

Every triangle met by any period-two column therefore needs at least two such columns: choose one of the double edges also met by that column. Each of the eight period-two columns meets only one triangle. At least three triangles receive no period-two column.

For any such untouched triangle and every E, we have b=3. The two rows in E have overlap three. Exactly three columns contain them both, necessarily of period three, and these three must all meet every untouched triangle. The four double edges use disjoint triples of columns, since a period-three column contains at most one double edge. Choose two untouched triangles. The twelve columns in those four triples each contribute one to their cross overlap, exceeding the required total of nine. This contradiction rules out the last shape.

The result concerns only the stated square incidence conditions. It makes no claim about solver runtime, deployed layouts or the frequency of these parameters.
